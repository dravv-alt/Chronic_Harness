"""Read-only projection from the single plan authority."""
from ...medication import Intake
from ...obligations import tasks


def agenda(plans):
    intake = Intake(plans)
    with plans.store.transaction():
        plan = plans.active()
        if not plan:
            return None, {}, ()
        return (plan,tasks(plan),
                intake.occurrences(plan.version))
