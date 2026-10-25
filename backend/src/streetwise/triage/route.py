from streetwise.settings import RoutingRules
from streetwise.triage.types import Decision, Route


def decide_route(decision: Decision, rules: RoutingRules) -> Route:
    """Fixed rules decide the route, never the model. Order matters and is tested:

    1. a reject type (not_relevant) is rejected, even at high priority; staff see it
       in the queue under "not relevant" and can restore it;
    2. high priority goes to a person;
    3. low confidence goes to a person;
    4. everything else is published.
    """
    if decision["type"] in rules["reject_types"]:
        return "reject"
    if decision["priority"] >= rules["approval_priority_at_or_above"]:
        return "needs_approval"
    if decision["confidence"] < rules["approval_confidence_below"]:
        return "needs_approval"
    return "publish"
