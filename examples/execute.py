"""Server-side only. Pass an explicit stage client and an approval callback that saves the journal or raises."""
from axiom_compose import Compose


def execute(client: Compose, kind: str, key: str, inputs: dict, approve_and_save):
    if not callable(approve_and_save): raise TypeError("Supply an approval callback")
    resource = {"agent":client.agents, "workflow":client.workflows, "module":client.modules}[kind]
    return resource.run(key, input=inputs, before_start=approve_and_save)


def recover(client: Compose, journal: dict):
    if client.identity.get()["grant_id"] != journal["grant_id"]:
        raise ValueError("Use the original grant")
    receipt = client.runs.recover(journal["request_id"])
    if receipt["release_hash"] != journal["submission"]["expected_release"]:
        raise ValueError("Unexpected release")
    return receipt
