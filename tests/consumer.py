"""Persistent loopback consumer. All inputs are synthetic and the release must be returned unchanged."""
import json
import sys

from axiom_compose import Compose, ComposeError

setup = json.loads(input())
assert setup["url"].startswith("http://127.0.0.1:")
client = Compose(api_url=setup["url"], api_key=setup["secret"], stage="dev")
me = client.identity.get()
assert me["principal_type"] == "service" and not me["permissions"]["resources"]
assert {c["kind"] for c in me["permissions"]["categories"]} == {"agent","workflow","module"}
for line in sys.stdin:
    results = []
    for item in json.loads(line):
        kind, key = item["kind"], item["key"]
        found = [row for row in client.capabilities.search(key,kind=kind)["items"] if row["key"] == key]
        if item.get("absent"):
            assert not found
            continue
        detail = client.capabilities.describe(kind,key)
        assert found and found[0]["execution"] == detail["execution"]
        assert detail["classification_source"] == "automatic"
        if item.get("blocked"):
            assert detail["execution"]["reason"] == "external_action_required"
            continue
        release = client.capabilities.resolve(kind,key)
        journal = []
        if item.get("lost"):
            try:
                client.modules.run(key,input=item["input"],before_start=journal.append)
            except ComposeError as error:
                assert error.code == "invalid_response" and error.recovery["request_id"] == journal[0]["request_id"]
            else:
                raise AssertionError("Expected lost acknowledgement")
            restarted = Compose(api_url=setup["url"],api_key=setup["secret"],stage="dev")
            receipt = restarted.runs.recover(journal[0]["request_id"])
            assert receipt["components"] == release["components"] and receipt["release_hash"] == release["release_hash"]
            assert restarted.runs.outputs(receipt["run_id"])["output"]["unexplained"] == "0"
            assert restarted.runs.start(journal[0]["submission"],request_id=receipt["request_id"]) == receipt
            continue
        result = getattr(client,kind+"s").run(key,input=item["input"],expected_release=release["release_hash"],before_start=journal.append)
        assert result.receipt["status"] == "succeeded" and result.output and result.usage["attempts"]
        assert client.runs.recover(journal[0]["request_id"]) == result.receipt
        if kind == "module":
            assert result.output["movement"] == "20" and result.output["unexplained"] == "0" and result.output["unit"] == "USD million"
        results.append([release["version"],release["release_hash"],result.receipt["run_id"]])
    print(json.dumps(results),flush=True)
