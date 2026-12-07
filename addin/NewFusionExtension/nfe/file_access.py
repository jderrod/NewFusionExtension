"""Select the owning Fusion team and reject files that cannot be saved."""
from .ops_base import OpsError


def prepare_file(data, file):
    owner = file.parentProject.parentHub
    active = data.activeHub
    if active is None or active.id != owner.id:
        try:
            data.activeHub = owner
        except Exception as exc:
            raise OpsError("Cannot switch to the owning team %s for %s: %s" %
                           (owner.name, file.name, exc)) from exc
        if data.activeHub is None or data.activeHub.id != owner.id:
            raise OpsError("Select the owning team %s in Fusion before opening %s" % (owner.name, file.name))
    if file.isReadOnly:
        raise OpsError("%s is read-only in team %s. Check project edit permissions and whether "
                       "another user has reserved the model; no parameters were changed or outputs exported."
                       % (file.name, owner.name))
