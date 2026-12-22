"""Read-only projection from the single plan authority."""
from ...medication import Intake
from ...run_store import digest


def agenda(plans):
    intake = Intake(plans)
    with plans.store.transaction():
        plan = plans.active()
        if not plan:
            return None, {}, ()
        return (plan,{digest(f"{plan.version}/task/{i}"):t for i,t in enumerate(plan.obligations)},
                intake.occurrences(plan.version))
