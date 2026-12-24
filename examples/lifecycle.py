"""Two-phase loopback rehearsal. The fixture supplies isolated grants on stdin, never command-line keys."""
import json
import sys
import uuid

from axiom_compose import Compose, ComposeError


def rehearse(options):
    url = f"http://127.0.0.1:{int(options['port'])}/v2"
    clients = {label: Compose(api_url=url, api_key=key, stage=label if label in ("stage","production") else "dev")
               for label,key in options["keys"].items()}

    def write(role, operation, *args):
        request_id = str(uuid.uuid4())
        with open(options["journal"], "a") as records:
            print(role, operation.__name__, request_id, file=records)
        # On a lost response recover with this UUID and grant. Never allocate a new UUID for a retry.
        receipt = operation(*args, request_id=request_id)
        assert clients[role].changes.recover(request_id) == receipt
        return receipt

    author = clients["author"]
    if "subjects" not in options:
        subjects = {}
        for kind, api in [("agent",author.agents), ("workflow",author.workflows)]:
            body = {"name": "Welcome reviewer", "definition": options["definition"]} if kind == "agent" else {
                "name":"Welcome campaign", "steps":[
                    {"id":"proposal","agent":subjects["agent"],"version":"1","inputs":{"brief":"input.brief"}},
                    {"id":"review","agent":subjects["agent"],"version":"1","inputs":{"brief":"proposal.answer"}}]}
            key = write("author", api.create, body)["key"]
            subjects[kind] = key
            draft = api.get(key)
            edits = {"definition":dict(draft["definition"], instructions="Improve {brief}.")} if kind == "agent" else {"description":"Two reviews"}
            edited = write("author", api.update, key, dict(edits,revision=draft["revision"]))
            test = write("author", api.test, key, {"revision":edited["revision"],"mode":"mock","input":{"brief":"Welcome!"}})
            result = author.draft_tests.wait(test["test_id"], timeout=10)
            assert result["status"] == "succeeded" and result["test"]["mock"] and result["output"]
            visible = write("author", api.set_visibility, key, {"revision":edited["revision"],"visibility":"public"})
            write("author", api.publish, key, {"revision":visible["revision"],"change_note":"First QA version"})
        return subjects

    for kind, key in options["subjects"].items():
        def api(role):
            return getattr(clients[role], kind+"s")

        draft = api("author").get(key)
        try:
            write("viewer",api("viewer").publish,key,{"revision":draft["revision"],"change_note":"Forbidden"})
        except ComposeError as error:
            assert error.status in (403,404)
        else:
            raise AssertionError("Viewer published")
        for version in ("1","2"):
            if version == "2":
                edit = write("author",api("author").update,key,{"revision":draft["revision"],"description":"Revision two"})
                write("author",api("author").publish,key,{"revision":edit["revision"],"change_note":"Second QA version"})
            state = api("review").effects(key)
            # Automatic attestation is only for the known synthetic fixture.
            assert state["classification"] == "read" and state["dependencies"] == ["model"]
            write("review",api("review").review_effects,key,{"effects":"read","expected_review":None,
                "expected_release":state["release"]["release_hash"],"note":"Inspected fixture and model pins"})
            assert clients["viewer"].capabilities.describe(kind,key)["effects"] == "read"
            for role in ("stage","production"):
                history = api(role).deployments(key)
                body = {"version":version,"stage":role,"expected_target":history["target"]["token"],"note":"Synthetic QA"}
                if role == "production":
                    assert history["source"]["version"] == version
                    body["expected_source"] = history["source"]["token"]
                write(role,api(role).deploy,key,body)
        prod = api("production")
        write("production",prod.deploy,key,{"version":"1","stage":"production","rollback":True,
            "expected_target":prod.deployments(key)["target"]["token"],"note":"Rehearse recovery"})
        assert [item["version"] for item in prod.deployments(key)["items"]] == ["1","2","1"]
    return "rolled back"


if __name__ == "__main__":
    print(json.dumps(rehearse(json.load(sys.stdin))))
