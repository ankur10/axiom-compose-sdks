from axiom_compose import Compose

client = Compose.from_env()
me = client.identity.get()
print(me["workspace_id"], me["stage"])
for item in client.capabilities.iterate(kind="agent", limit=10):
    print(item["key"], item["purpose"])
