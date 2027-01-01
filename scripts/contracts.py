import json
import re
import sys
from pathlib import Path

from app.core.contracts import Event, Intent
from app.core.domain import Bot, Group
from app.main import app
from app.modules.operations.pilot import Pilot
from app.modules.research.lab import Experiment
from app.modules.research.paper_cloud import Grant, Revoke
from app.modules.research.quality import Evaluation
from app.modules.research.research import Profile, Source
from app.modules.research.review import Proposal
from app.modules.trading.dispute import CashEvidence
from app.modules.trading.reduction import Reduction


def generate(write=False):
    path = Path("docs/contracts")
    path.mkdir(exist_ok=True)
    data = app.openapi()
    examples = re.findall(
        r"```json\s*(.*?)\s*```",
        Path("docs/requirements/Trading_Plattform_Requirements.md").read_text("utf8"),
        re.S,
    )
    assert examples
    for ex in examples:
        Event.model_validate_json(ex)
    for url, ops in data["paths"].items():
        for method, operation in ops.items():
            for key in re.findall(r"{(\w+)}", url):
                if not any(p["name"] == key for p in operation.get("parameters", [])):
                    operation.setdefault("parameters", []).append(
                        {"name": key, "in": "path", "required": True, "schema": {"type": "string"}}
                    )
            if method in ("post", "patch") and "/auth/" not in url:
                operation.setdefault("parameters", []).extend(
                    [
                        {"name": k, "in": "header", "required": True, "schema": {"type": "string"}}
                        for k in ("X-CSRF", "X-Mode", "X-Generation", "X-Account", "Idempotency-Key")
                    ]
                )
    data["paths"]["/api/v1/paper-cloud/{kind}/{id}"]["get"]["parameters"].append(
        {"name": "profile", "in": "query", "required": True, "schema": {"type": "string"}}
    )
    for url, model in {
        "/paper-cloud/grant": Grant,
        "/paper-cloud/revoke": Revoke,
        "/bots": Bot,
        "/hypotheses": Experiment,
        "/discrepancies/cash": CashEvidence,
        "/sources": Source,
        "/risk-groups": Group,
        "/models": Profile,
        "/proposals": Proposal,
        "/events/{id}/evaluate": Evaluation,
        "/safety/reduce": Reduction,
        "/safety/reduce-preview": Reduction,
        "/settings/pilot-preview": Pilot,
    }.items():
        path_schema = model.model_json_schema(ref_template="#/components/schemas/{model}")
        definitions = data.setdefault("components", {}).setdefault("schemas", {})
        definitions.update(path_schema.pop("$defs", {}))
        definitions[model.__name__] = path_schema
        data["paths"]["/api/v1" + url]["post"]["requestBody"]["content"]["application/json"]["schema"] = {
            "$ref": "#/components/schemas/" + model.__name__
        }
    for name, value in {
        "openapi": data,
        **{
            obj.__name__: obj.model_json_schema()
            for obj in (Bot, Group, Pilot, Source, Profile, Event, Intent, Reduction, Proposal, Evaluation)
        },
    }.items():
        file = path / (name + ".json")
        text = json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
        if write:
            file.write_text(text, "utf8")
        else:
            assert file.read_text("utf8") == text, str(file)


if __name__ == "__main__":
    generate("--write" in sys.argv)
