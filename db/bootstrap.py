"""One-time SQL administrator bootstrap, executed only on the private runner."""

import argparse
import os

from db.migrate import migrate
from infra.grant_access import grant

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--api-name", required=True)
    parser.add_argument("--api-client-id", required=True)
    parser.add_argument("--runner-name", required=True)
    parser.add_argument("--runner-client-id", required=True)
    parser.add_argument("--repair-identity-sids", action="store_true")
    args = parser.parse_args()
    token = os.environ.pop("VISITORS_BOOTSTRAP_TOKEN")
    migrate(token)
    grant(args.api_name, args.api_client_id, False, token, repair_sid=args.repair_identity_sids)
    grant(args.runner_name, args.runner_client_id, True, token, repair_sid=args.repair_identity_sids)
