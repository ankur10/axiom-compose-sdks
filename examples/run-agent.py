import os
from uuid import uuid4

from axiom_compose import Compose

client = Compose.from_env()
request_id = os.environ.get("AXIOM_REQUEST_ID") or str(uuid4())
print("Request ID:", request_id, flush=True)

run = client.start_agent(os.environ["AXIOM_AGENT_KEY"], {"topic": "Quarterly results"},
                         idempotency_key=request_id)
print("Run ID:", run["id"], flush=True)
result = client.wait(run["id"])
if result["status"] != "SUCCEEDED":
    raise RuntimeError(f"{result['status']}: {result['error']}")
print(result["output"])
