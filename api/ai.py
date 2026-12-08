"""
AI layer for Azimuth AI (Claude API).

1. ask()       "Ask Azimuth": Claude answers questions about the CURRENT design. It has no solar numbers of its own;
               every number comes from a tool that reads the design or re-runs the engine ("what if" changes).
2. read_bill() Reads an electricity-bill photo/PDF and returns the monthly kWh values it can see.

Credentials: the Anthropic SDK reads ANTHROPIC_API_KEY (or an `ant auth login` profile). Without them both
functions raise AINotConfigured and the website falls back to its built-in behaviour.
"""

import json

import anthropic

from solar_designer.design import run_design

MODEL = "claude-opus-5-5"
FALLBACK_BETA = "server-side-fallback-2026-07-01"   # if Opus declines on a safety category, the API re-runs on a fallback model
MAX_TOOL_ROUNDS = 6

_client = None


class AINotConfigured(Exception):
    pass


def _get_client():
    global _client
    if _client is None:
        try:
            _client = anthropic.Anthropic()
        except Exception as e:          # no credentials found at all
            raise AINotConfigured(str(e))
    return _client


def _call(**kwargs):
    try:
        return _get_client().beta.messages.create(model=MODEL, betas=[FALLBACK_BETA], fallbacks="default", **kwargs)
    except TypeError as e:              # SDK found no credentials (no ANTHROPIC_API_KEY, token or profile)
        if "authentication" in str(e).lower():
            raise AINotConfigured("no Anthropic credentials: set ANTHROPIC_API_KEY before starting the server")
        raise
    except anthropic.AuthenticationError as e:
        raise AINotConfigured(f"API key rejected: {e.message}")
    except anthropic.PermissionDeniedError as e:
        raise AINotConfigured(f"API key lacks permission: {e.message}")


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
        "input_schema": {"type": "object", "properties": {"section": {"type": "string", "enum": SECTIONS}},
                         "required": ["section"], "additionalProperties": False},
        "strict": True,
    },
    {
        "name": "run_what_if",
        "description": "Re-run the full design engine with some inputs changed, and return the new headline numbers. "
                       "Only include what changes. tilt: force one tilt in degrees (0–40). battery_kwh: force one "
                       "battery size (0 = none). usage_scale: multiply all 12 monthly bills (e.g. 1.2 = 20% more use). "
                       "roof_length_ns_m / roof_width_ew_m: new roof size. critical_load_kw and backup_hours: backup needs.",
        "input_schema": {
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
            "additionalProperties": False,
        },
    },
]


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
    messages = []
    for h in (history or [])[-8:]:
        if h.get("role") in ("user", "assistant") and h.get("text"):
            messages.append({"role": h["role"], "content": h["text"]})
    while messages and messages[0]["role"] != "user":
        messages.pop(0)
    messages.append({"role": "user", "content": question})

    used, state = [], {"what_if": None}
    for _ in range(MAX_TOOL_ROUNDS):
        resp = _call(max_tokens=16000, system=SYSTEM, tools=TOOLS, output_config={"effort": "medium"},
                     messages=messages)
        if resp.stop_reason == "refusal":
            return {"answer": "I can't help with that request.", "tools": used, "what_if": None}
        if resp.stop_reason != "tool_use":
            text = "".join(b.text for b in resp.content if b.type == "text").strip()
            return {"answer": text or "I could not find an answer in the design.", "tools": used,
                    "what_if": state["what_if"]}
        messages.append({"role": "assistant", "content": resp.content})
        results = []
        for block in resp.content:
            if block.type != "tool_use":
                continue
            used.append(block.name)
            try:
                out = _run_tool(block.name, dict(block.input), design, state)
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": json.dumps(out, ensure_ascii=False)})
            except Exception as e:          # tell Claude the tool failed instead of crashing the chat
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": f"Error: {e}", "is_error": True})
        messages.append({"role": "user", "content": results})
    return {"answer": "That took too many steps. Please ask a more specific question.", "tools": used,
            "what_if": state["what_if"]}


# ---------------------------------------------------------------------------------------------------------
# 2. Bill reading (vision + structured output)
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
                      "required": ["month", "kwh"], "additionalProperties": False},
        },
        "sanctioned_load_kw": {"type": "number", "description": "Sanctioned/contract load in kW, or 0 if not shown"},
        "tariff_category": {"type": "string", "description": "Tariff category as printed, or empty string"},
        "utility": {"type": "string", "description": "Utility name (e.g. DESCO, DPDC, BREB), or empty string"},
        "notes": {"type": "string", "description": "One short sentence on anything unclear or unreadable"},
    },
    "required": ["months_found", "sanctioned_load_kw", "tariff_category", "utility", "notes"],
    "additionalProperties": False,
}


def read_bill(data_b64, media_type):
    if media_type == "application/pdf":
        doc = {"type": "document", "source": {"type": "base64", "media_type": media_type, "data": data_b64}}
    elif media_type in ("image/jpeg", "image/png", "image/webp", "image/gif"):
        doc = {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": data_b64}}
    else:
        raise ValueError("Upload a JPG, PNG, WEBP, GIF or PDF.")
    resp = _call(
        max_tokens=4000, output_config={"effort": "low", "format": {"type": "json_schema", "schema": BILL_SCHEMA}},
        messages=[{"role": "user", "content": [doc, {"type": "text", "text":
            "This is a Bangladeshi electricity bill (it may be in Bangla or English). Extract the electricity use in kWh "
            "(units) for every month that is printed, including any consumption-history table. Use only numbers you "
            "can read on the bill; do not guess missing months."}]}])
    if resp.stop_reason == "refusal":
        raise ValueError("The bill could not be read.")
    text = next(b.text for b in resp.content if b.type == "text")
    out = json.loads(text)
    out["months_found"] = [m for m in out["months_found"] if 1 <= m["month"] <= 12 and 0 <= m["kwh"] < 1e8]
    return out
