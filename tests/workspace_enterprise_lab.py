"""Two independent enterprise processes sharing an isolated database."""

import json
import sys
from functools import partial

from tests import workspace_team_lab

cluster = partial(workspace_team_lab.cluster, enterprise=True)
launch = partial(workspace_team_lab.launch, enterprise=True)


if __name__ == "__main__":
    with cluster() as socket, launch(socket, initialize=True) as a, launch(socket) as b:
        print(json.dumps([a, b]), flush=True)
        sys.stdin.readline()
