"""Synthetic wire examples, independent of the SDKs and the generated schemas."""
import json
from pathlib import Path

ENTRIES = json.loads(Path(__file__).with_name("entries.json").read_text())
REQUEST, RUN, COMPANY, OP, SOURCE, WORKSPACE, EXTRACTION, RESEARCH = [f"00000000-0000-4000-8000-{n:012}" for n in range(1, 9)]
NOW = "2026-12-23T12:00:00Z"
SUBJECT = {"kind": "module", "key": ENTRIES["key"]}
BODY = {"capability": SUBJECT, "expected_release": "a" * 64, "input": {"lines": [{"amount": "1.20", "side": "credit", "date": "2026-12-23"}]}}
RELEASE = {"components": [{**SUBJECT, "definition_hash": "b"*64, "version": "1"}], "capability": SUBJECT, "workspace_id": WORKSPACE, "stage": "stage", "version": "1", "release_hash": BODY["expected_release"]}
RECEIPT = {**RELEASE, "run_id": RUN, "request_id": REQUEST, "status": "succeeded", "created_at": NOW, "started_at": NOW,
           "completed_at": NOW, "mock": None, "cancellation_requested": False, "approvals": [], "error": None, "message": None,
           "outputs": f"/runs/{RUN}/outputs", "usage": {"attempts": 1, "models": [], "model": None, "total_tokens": 0, "input_tokens": 0, "output_tokens": 0},
           "cost": {"status": "unavailable"}}
OUTPUTS = {"run_id": RUN, "release_hash": RELEASE["release_hash"], "output": {"amount": "9007199254740993.00", "count": 2**53 - 1}}
SUMMARY = {**SUBJECT, "classification_source":"automatic", "requirements":["calculation"], "missing_permissions":[],
           "execution":{"decision":"conditional","reason":"release_and_inputs_required"}, "name": "Entry totals", "purpose": "Total entries", "category": "finance", "stage": "stage",
           "version": "1", "detail": "/capabilities/module/" + SUBJECT["key"], "effects": "local_calculation",
           "documentation_revision": "1", "autonomous": True, "missing_descriptions": 0, "example_validated": True}
SCHEMA = {**SUMMARY, "description": "Totals the supplied entries.", "examples": [], "use_when": [], "avoid_when": [], **ENTRIES,
          "limitations": [], "dependencies": [], "timeout_seconds": 30, "billing": "compute", "documentation_gaps": []}
ACCESS = {"kind": "module", "id": SUBJECT["key"], "operations": {"run.start": {"decision": "allowed"}}}
IDENTITY = {"permissions":{"categories":[{"kind":"module","actions":["run.start"]}],"resources":[],"discovery":["module","data"],"excluded":[],
            "file_upload":True,"reviewed_calculations":False,"upstream":False},"policy_revision":"f"*64,"spending_limits":{"monthly_model_runs":0},
            "grant_id": OP, "available_stages": ["dev", "stage"], "reviewed_calculations": False, "file_upload": True, "connection_id": REQUEST, "name": "Example", "principal_type": "service", "principal_id": RUN, "client_id": SOURCE,
            "client_name": "Example", "workspace_id": WORKSPACE, "workspace_name": "Fixtures", "stage": "stage",
            "profile": "operator", "discovery": ["module", "data"], "expires_at": "2030-01-01T00:00:00Z", "operations": {}}
PREPARATION = {"company": COMPANY, "tracked": True, "collection": {"state": "succeeded", "operation_id": OP},
               "readable_filings": 0, "missing": ["prices", "statements", "readable_filings"], "financial_at": NOW, "statement_date": None, "price_date": None, "filings": 0,
               "latest_filing": None, "extraction": "none", "extraction_started_at": None, "extraction_finished_at": None,
               "research": {"state": "none", "available": False, "previous": False, "failed_batches": 0, "started_at": None,
                            "written_at": None, "data_as_of": None, "sources": None}}


def operation(key):
    action, id = {SOURCE: ("collect", OP), RUN: ("extract_facts", EXTRACTION), OP: ("research", RESEARCH)}[key]
    return {"action": action, "operation_id": id, "request_id": key, "company": COMPANY, "components": [], "metering": None, "sources": None,
            "state": "succeeded", "status_url": f"/operations/{id}", "result_url": f"/data/market.company/{COMPANY}/preparation",
            "latest_attempt": True, "collection_outcome": None, "run_id": None, "release_hash": None, "requested_at": NOW,
            "finished_at": NOW, "failed_batches": 0, "preparation": PREPARATION}


PAGE = {"total": 0, "items": [], "next_offset": None}
READING = {"reading": False, "documents": 0, "documents_read": 0}
SAVED = {
    "target": {"url": "https://example.invalid/", "title": "Example", "created_at": NOW},
    "lines": PAGE, "prices": {**PAGE, "listing": "EX", "currency": "USD", "interval": "day"},
    "actions": {"items": [], "next_offset": None}, "documents": PAGE,
    "financials": {**PAGE, "statement": "income", "period": "annual", "currency": None, "fetched_at": None},
    "profile": {"id": COMPANY, "name": "Example", "country": "US", "sector": None, "industry": None, "website": None,
                "summary": None, "status": "active", "tracked": True, "listings": []},
    "analysis": {"company": "Example", "company_id": COMPANY, "profile": "general", "currency": None, "price_currency": None,
                 "data_as_of": NOW, "metrics": [], "findings": [], "peer_values": [], "workings": [], "working_inputs": [], "notes": []},
    "passages": {**PAGE, "document_id": OP, "title": "Report", "kind": "annual", "filed_at": NOW, "state": "done", "page_count": 0},
    "peers": {"sector": None, "industry": None, "sub_sector": None, "basis": None, "items": []},
    "scenario": {"snapshot_id": "a"*64, "scenario": "base", "currency": "USD", "price_currency": "USD", "unit": "million", "years": [],
                 "wacc": 0.1, "terminal_growth": 0.03, "terminal_share": 0.6, "value_per_share": 101, "enterprise_value": 1100, "equity_value": 1010,
                 "terminal_method": "growth", "exit_multiple": 12, "revolver": 0, "warnings": [], "receipt": "b"*64},
    "sec_snapshot": {"schema": "market.sec.v1", "cik": "0000000001", "cutoff": NOW[:10], "periods": [], "ttm_usd": {}, "snapshot_id": "b"*64},
    "model_snapshot": {"schema": "market.model.v1", "company": "Example", "listing": None, "currency": None, "price_currency": None,
                       "as_of": NOW[:10], "price_date": None, "source": "fixture", "derived": [], "peer_ids": [], "statements": [],
                       "model": None, "reason": "No statements", "snapshot_id": SOURCE},
    "preparation": PREPARATION, "summaries": {"items": []}, "comparisons": {"items": []}, "asks": {"items": []},
    "facts": {"state": "none", "deployed": False, "message": None, "started_at": None, "error": None, "documents_read": 0,
              "documents": 0, "dropped": 0, "failed": 0, "too_long": 0, "facts": []},
    "said": {**READING, "series": [], "guidance": []}, "reported": {**READING, "checks": []},
    "research": {"state": "none", "data_as_of": None, "written_at": None, "previous": False, "answers": [], "failed_batches": 0,
                 "summary": None, "sections": [], "news": [], "next_offset": None,
                 "coverage": {"included": ["answers"], "total_answers": 0, "matched_answers": 0, "returned_answers": 0, "missing_questions": []}},
}
