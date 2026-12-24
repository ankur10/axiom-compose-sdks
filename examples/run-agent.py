"""Run only with a previously reviewed release and saved request UUID."""
import os
from axiom_compose import Compose
from axiom_compose.models import Submission

client = Compose.from_env()
submission: Submission = {
    "capability": {"kind": "agent", "key": os.environ["AXIOM_AGENT_KEY"]},
    "expected_release": os.environ["AXIOM_EXPECTED_RELEASE"],
    "input": {"topic": "Quarterly results"},
}
run = client.runs.start(submission, request_id=os.environ["AXIOM_REQUEST_ID"])
print("Run ID:", run["run_id"], flush=True)
run = client.runs.wait(run["run_id"], timeout=60)
if run["status"] != "succeeded": raise RuntimeError(run["status"])
result = client.runs.outputs(run["run_id"])
if result["run_id"] != run["run_id"] or result["release_hash"] != submission["expected_release"]:
    raise RuntimeError("Unexpected execution receipt")
print(result["output"])
