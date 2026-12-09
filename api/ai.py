"""
AI layer for Azimuth AI (Google Gemini API).

1. ask()       "Ask Azimuth": Gemini answers questions about the CURRENT design. It has no solar numbers of its own;
               every number comes from a tool that reads the design or re-runs the engine ("what if" changes).
2. read_bill() Reads an electricity-bill photo/PDF and returns the monthly kWh values it can see.

Key: set GEMINI_API_KEY (or GOOGLE_API_KEY) before starting the server. Without it both functions raise
AINotConfigured and the website falls back to its built-in behaviour. Model: GEMINI_MODEL, default "gemini-flash-latest".
"""

import base64
import json
import os

from google import genai
from google.genai import errors, types

from solar_designer.design import run_design

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash")
# If a model is overloaded or unavailable, try the next one (all checked against this key's model list, 9 Dec 2026).
FALLBACK_MODELS = ["gemini-3.5-flash", "gemini-flash-latest", "gemini-3.8-flash", "gemini-3.5-flash-lite"]
TIMEOUT_MS = 25_000
MAX_TOOL_ROUNDS = 6

_client = None


class AINotConfigured(Exception):
    pass


class AIRateLimited(Exception):
    pass


class AIServiceError(Exception):
    pass


def _get_client():
    global _client
    if _client is None:
        key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
        if not key:
            raise AINotConfigured("no Gemini key: set GEMINI_API_KEY before starting the server")
        # One attempt per model with a time limit: a busy model fails fast and we move to the next one
        # (the SDK's default retries made a busy model hang for over a minute, ERRORS.md E-017).
        _client = genai.Client(api_key=key, http_options=types.HttpOptions(
            timeout=TIMEOUT_MS, retry_options=types.HttpRetryOptions(attempts=1)))
    return _client


def _generate(contents, config):
    models = [MODEL] + [m for m in FALLBACK_MODELS if m != MODEL]
    last = None
    for model in models:
        try:
            return _get_client().models.generate_content(model=model, contents=contents, config=config)
        except errors.ClientError as e:
            if e.code in (400, 401, 403) and "key" in str(e).lower():
                raise AINotConfigured(f"Gemini rejected the API key ({e.code})")
            if e.code in (404, 429):          # model retired / quota for this model: try the next model
                last = e
                continue
            raise AIServiceError(f"Gemini request failed ({e.code})")
        except errors.ServerError as e:       # 500/503/504: overloaded or timed out, try the next model
            last = e
            continue
        except errors.APIError as e:
            raise AIServiceError(f"Gemini service error ({getattr(e, 'code', '?')})")
        except Exception as e:                # network timeout
            if "timeout" in type(e).__name__.lower() or "timed out" in str(e).lower():
                last = e
                continue
            raise
    if getattr(last, "code", None) == 429:
        raise AIRateLimited(str(last))
    raise AIServiceError("All Gemini models are busy right now. Please try again in a minute.")


# ---------------------------------------------------------------------------------------------------------
# 1. Assistant with engine tools
# ---------------------------------------------------------------------------------------------------------
SYSTEM = """You are Ask Azimuth, the assistant inside Azimuth AI, a rooftop solar design tool for solar companies (EPCs) \
and building owners in Bangladesh.

You answer questions about ONE design: the one the user is looking at. You have tools that read that design and that \
re-run the design engine with changed inputs.

Rules:
- Every number you state must come from a tool result in this conversation. Never estimate, recall or invent solar \
figures. If no tool can answer, say what is missing.
- Prices, tariffs, net-metering limits, outage patterns and equipment datasheets in the engine are placeholders. Mention \
this when an answer depends on money.
- The engine was validated against NREL SAM (−0.0% yearly, ±1.4% monthly on a 5 kWp test case); you may say so.
- Answer in the user's language (English or Bangla). Keep answers short: 2–5 sentences, plain words, units on every \
number, ৳ for taka. Use a short list only when comparing options.
- For "what if" questions (another tilt, battery size, roof size, more or less electricity use), call run_what_if and \
compare the result with the current design."""

SECTIONS = ["summary", "site", "layout", "tilt_table", "energy", "inverter", "strings", "cables", "grid", "balance",
            "battery", "finance", "boq", "options", "assumptions"]

TOOLS = [
    {
        "name": "get_design_section",
        "description": "Read one section of the current design. 'summary' gives the headline numbers. Other sections: "
                       "site (location, roof, weather), layout (panels, rows, pitch), tilt_table (energy per tilt), "
                       "energy (yearly/monthly kWh, performance ratio), inverter (sizes compared), strings (voltage "
                       "checks), cables, grid (net-metering checks), balance (solar used/exported/imported), battery, "
                       "finance (bill, CAPEX, payback, NPV, IRR, LCOE), boq (parts list), options (all designs ranked), "
                       "assumptions (placeholders).",
        "schema": {"type": "object", "properties": {"section": {"type": "string", "enum": SECTIONS}},
                   "required": ["section"]},
    },
    {
        "name": "run_what_if",
        "description": "Re-run the full design engine with some inputs changed, and return the new headline numbers. "
                       "Only include what changes. tilt: force one tilt in degrees (0-40). battery_kwh: force one "
                       "battery size (0 = none). usage_scale: multiply all 12 monthly bills (e.g. 1.2 = 20% more use). "
                       "roof_length_ns_m / roof_width_ew_m: new roof size. critical_load_kw and backup_hours: backup needs.",
        "schema": {
            "type": "object",
            "properties": {
                "tilt": {"type": "integer"},
                "battery_kwh": {"type": "number"},
                "usage_scale": {"type": "number"},
                "roof_length_ns_m": {"type": "number"},
                "roof_width_ew_m": {"type": "number"},
                "critical_load_kw": {"type": "number"},
                "backup_hours": {"type": "integer"},
            },
        },
    },
]

_GEMINI_TOOLS = [types.Tool(function_declarations=[
    types.FunctionDeclaration(name=t["name"], description=t["description"], parameters_json_schema=t["schema"])
    for t in TOOLS])]


def summary(d):
    f, e = d["finance"], d["energy"]
    return {
        "project": d["inputs"].get("project_name"), "location": [d["site"]["lat"], d["site"]["lon"]],
        "roof_m": [d["site"]["roof"]["length_ns_m"], d["site"]["roof"]["width_ew_m"]],
        "panels": d["layout"]["panels_used"], "kwp": d["layout"]["kwp"], "tilt_deg": d["layout"]["tilt"],
        "inverter_kw": d["inverter"]["kw"], "strings": f"{d['strings']['strings']} x {d['strings']['panels_per_string']}",
        "battery_kwh": d["battery"]["kwh"], "annual_kwh": e["annual_kwh"], "specific_kwh_kwp": e["specific_kwh_kwp"],
        "performance_ratio": e["performance_ratio"], "solar_share_of_use": d["balance"]["self_sufficiency"],
        "capex_bdt": f["capex"], "saving_year1_bdt": f["saving"], "payback_years": f["payback"], "npv_bdt": f["npv"],
        "irr": f["irr"], "lcoe_bdt_per_kwh": f["lcoe"],
    }


def _section(d, name):
    if name == "summary":
        return summary(d)
    if name == "finance":
        return {k: v for k, v in d["finance"].items() if k != "cashflow"} | {"cashflow_years_0_5_10_25": [
            c for c in d["finance"]["cashflow"] if c["year"] in (0, 5, 10, 25)]}
    return d.get(name)


def _what_if(d, args):
    inp = json.loads(json.dumps(d["inputs"]))
    if "tilt" in args:
        if not 0 <= args["tilt"] <= 40:
            raise ValueError("tilt must be between 0 and 40 degrees")
        inp["tilts"] = [int(args["tilt"])]
    if "battery_kwh" in args:
        if not 0 <= args["battery_kwh"] <= 2000:
            raise ValueError("battery_kwh must be between 0 and 2000")
        inp["batteries_kwh"] = [float(args["battery_kwh"])]
        if args["battery_kwh"] > 0 and not inp.get("critical_load_kw"):
            inp["critical_load_kw"] = 20.0
    if "usage_scale" in args:
        if not 0.1 <= args["usage_scale"] <= 10:
            raise ValueError("usage_scale must be between 0.1 and 10")
        inp["monthly_kwh"] = [m * args["usage_scale"] for m in inp["monthly_kwh"]]
    for k, key in (("roof_length_ns_m", "length_ns_m"), ("roof_width_ew_m", "width_ew_m")):
        if k in args:
            if not 4 <= args[k] <= 2000:
                raise ValueError(f"{k} must be between 4 and 2000 m")
            inp["roof"][key] = float(args[k])
    if "critical_load_kw" in args:
        inp["critical_load_kw"] = max(0.0, float(args["critical_load_kw"]))
    if "backup_hours" in args:
        inp["backup_hours"] = max(0, min(12, int(args["backup_hours"])))
    new = run_design(inp)
    return new, {"changed": args, "new": summary(new), "current": summary(d)}


def _run_tool(name, args, design, state):
    if name == "get_design_section":
        if args.get("section") not in SECTIONS:
            raise ValueError(f"section must be one of {SECTIONS}")
        return _section(design, args["section"])
    if name == "run_what_if":
        new, out = _what_if(design, args)
        state["what_if"] = new
        return out
    raise ValueError(f"unknown tool {name}")


def ask(question, design, history=None):
    """Returns {"answer": str, "tools": [names], "what_if": design or None}."""
    contents = []
    for h in (history or [])[-8:]:
        if h.get("role") in ("user", "assistant") and h.get("text"):
            role = "user" if h["role"] == "user" else "model"
            contents.append(types.Content(role=role, parts=[types.Part.from_text(text=h["text"])]))
    while contents and contents[0].role != "user":
        contents.pop(0)
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=question)]))

    config = types.GenerateContentConfig(
        system_instruction=SYSTEM, tools=_GEMINI_TOOLS,
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True))   # we run the tools ourselves
    used, state = [], {"what_if": None}
    for _ in range(MAX_TOOL_ROUNDS):
        resp = _generate(contents, config)
        calls = resp.function_calls or []
        if not calls:
            text = (resp.text or "").strip()
            return {"answer": text or "I could not find an answer in the design.", "tools": used,
                    "what_if": state["what_if"]}
        contents.append(resp.candidates[0].content)
        parts = []
        for call in calls:
            used.append(call.name)
            try:
                out = _run_tool(call.name, dict(call.args or {}), design, state)
                parts.append(types.Part.from_function_response(name=call.name, response={"result": out}))
            except Exception as e:          # tell the model the tool failed instead of crashing the chat
                parts.append(types.Part.from_function_response(name=call.name, response={"error": str(e)}))
        contents.append(types.Content(role="user", parts=parts))
    return {"answer": "That took too many steps. Please ask a more specific question.", "tools": used,
            "what_if": state["what_if"]}


# ---------------------------------------------------------------------------------------------------------
# 2. Bill reading (vision + JSON output)
# ---------------------------------------------------------------------------------------------------------
BILL_SCHEMA = {
    "type": "object",
    "properties": {
        "months_found": {
            "type": "array",
            "description": "Every month whose electricity use in kWh is printed on the bill (current month and any history table).",
            "items": {"type": "object",
                      "properties": {"month": {"type": "integer", "description": "1 = January ... 12 = December"},
                                     "kwh": {"type": "number"}},
                      "required": ["month", "kwh"]},
        },
        "sanctioned_load_kw": {"type": "number", "description": "Sanctioned/contract load in kW, or 0 if not shown"},
        "tariff_category": {"type": "string", "description": "Tariff category as printed, or empty string"},
        "utility": {"type": "string", "description": "Utility name (e.g. DESCO, DPDC, BREB), or empty string"},
        "notes": {"type": "string", "description": "One short sentence on anything unclear or unreadable"},
    },
    "required": ["months_found", "sanctioned_load_kw", "tariff_category", "utility", "notes"],
}


def read_bill(data_b64, media_type):
    if media_type not in ("application/pdf", "image/jpeg", "image/png", "image/webp", "image/gif"):
        raise ValueError("Upload a JPG, PNG, WEBP, GIF or PDF.")
    try:
        data = base64.b64decode(data_b64, validate=True)
    except Exception:
        raise ValueError("The file could not be decoded.")
    prompt = ("This is a Bangladeshi electricity bill (it may be in Bangla or English). Extract the electricity use in kWh "
              "(units) for every month that is printed, including any consumption-history table. Use only numbers you "
              "can read on the bill; do not guess missing months.")
    resp = _generate([types.Part.from_bytes(data=data, mime_type=media_type), types.Part.from_text(text=prompt)],
                     types.GenerateContentConfig(response_mime_type="application/json",
                                                 response_json_schema=BILL_SCHEMA))
    try:
        out = json.loads(resp.text or "")
    except ValueError:
        raise ValueError("The bill could not be read.")
    out["months_found"] = [m for m in out.get("months_found", []) if 1 <= m.get("month", 0) <= 12 and 0 <= m.get("kwh", -1) < 1e8]
    for k, default in (("sanctioned_load_kw", 0), ("tariff_category", ""), ("utility", ""), ("notes", "")):
        out.setdefault(k, default)
    return out
