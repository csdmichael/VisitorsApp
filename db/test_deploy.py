import argparse
import base64
import io
import tarfile
import unittest
import urllib.error
import uuid
from unittest.mock import MagicMock, patch

from db.deploy import Azure, bundle, run
from infra.grant_access import grant


class AzureFake:
    def __init__(self, *, fail=False, bootstrap=False, delete_fails=False):
        self.fail = fail
        self.delete_fails = delete_fails
        self.calls = []
        self.deallocated = False
        self.deleted = False
        self.credential = self

    def get_token(self, scope):
        return argparse.Namespace(token="test-only-token")

    def request(self, method, url, data=None, *, allow_missing=False):
        self.calls.append((method, url, data))
        if "/deallocate?" in url:
            self.deallocated = True
        if method == "DELETE" and self.delete_fails:
            raise RuntimeError("Could not remove command")
        if method == "DELETE":
            self.deleted = True
        if method == "GET" and "runCommands/" in url:
            if self.deleted:
                return None
            return {"properties": {"instanceView": {
                "executionState": "Failed" if self.fail else "Succeeded",
                "exitCode": 1 if self.fail else 0,
                "output": "Migration test output",
            }}}
        if method == "GET" and "/instanceView?" in url:
            return {"statuses": [{"code": "PowerState/deallocated" if self.deallocated else "PowerState/running"}]}
        return {"location": "westus2"}


class DeployTests(unittest.TestCase):
    def args(self, bootstrap=False):
        return argparse.Namespace(
            subscription="test", resource_group="test", vm="runner",
            sql_server="example.database.windows.net", bootstrap=bootstrap,
            api_name="api", api_client_id="api-id", runner_client_id="runner-id", repair_identity_sids=False,
        )

    def test_migration_failure_is_not_success_and_still_deallocates(self):
        azure = AzureFake(fail=True)
        with patch("db.deploy.Azure", return_value=azure), self.assertRaisesRegex(RuntimeError, "exit 1"):
            run(self.args())
        self.assertEqual(azure.calls[-4][0], "DELETE")
        self.assertIn("/deallocate?", azure.calls[-2][1])
        self.assertTrue(azure.deallocated)

    def test_bootstrap_token_is_protected_not_in_script_and_payload_is_deleted(self):
        azure = AzureFake()
        with patch("db.deploy.Azure", return_value=azure):
            run(self.args(bootstrap=True))
        properties = next(data["properties"] for method, _, data in azure.calls if method == "PUT")
        self.assertNotIn("test-only-token", properties["source"]["script"])
        self.assertEqual(properties["protectedParameters"][0]["value"], "test-only-token")
        self.assertEqual(properties["protectedParameters"][0]["name"], "VISITORS_BOOTSTRAP_TOKEN")
        self.assertNotIn("$1", properties["source"]["script"])
        self.assertEqual(azure.calls[-4][0], "DELETE")
        self.assertIn("/deallocate?", azure.calls[-2][1])

    def test_cleanup_failure_still_deallocates(self):
        azure = AzureFake(delete_fails=True)
        with patch("db.deploy.Azure", return_value=azure), self.assertRaisesRegex(RuntimeError, "remove command"):
            run(self.args())
        self.assertIn("/deallocate?", azure.calls[-2][1])

    def test_regular_migration_bundle_excludes_bootstrap_identity_helper_and_application(self):
        with tarfile.open(fileobj=io.BytesIO(base64.b64decode(bundle(False)))) as archive:
            names = archive.getnames()
        self.assertIn("db/migrations/002_demo_dataset.sql", names)
        self.assertNotIn("infra/grant_access.py", names)
        self.assertFalse(any(name.startswith(("backend/", "frontend/")) for name in names))

    def test_transient_operation_conflict_is_retried(self):
        azure = Azure.__new__(Azure)
        azure.credential = AzureFake()
        conflict = urllib.error.HTTPError(
            "https://management.azure.com/test", 409, "Conflict", {}, io.BytesIO(b'{"error":{"code":"OperationNotAllowed"}}')
        )
        response = MagicMock()
        response.headers = {}
        response.__enter__.return_value = response
        response.read.return_value = b'{"location":"westus2"}'
        with patch("db.deploy.urllib.request.urlopen", side_effect=[conflict, response]) as request, patch(
            "db.deploy.time.sleep"
        ) as sleep:
            self.assertEqual(azure.request("GET", "/test"), {"location": "westus2"})
        self.assertEqual(request.call_count, 2)
        sleep.assert_called_once_with(10)

    def test_start_waits_for_control_plane_completion_not_just_running_power_state(self):
        azure = Azure.__new__(Azure)
        azure.credential = AzureFake()
        responses = []
        for body, headers in [
            (b'{}', {"Azure-AsyncOperation": "https://management.azure.com/operation"}),
            (b'{"status":"InProgress"}', {}),
            (b'{"status":"Succeeded"}', {}),
        ]:
            response = MagicMock()
            response.headers = headers
            response.read.return_value = body
            response.__enter__.return_value = response
            responses.append(response)
        with patch("db.deploy.urllib.request.urlopen", side_effect=responses) as request, patch(
            "db.deploy.time.sleep"
        ) as sleep:
            self.assertEqual(azure.request("POST", "/start", {}), {})
        self.assertEqual(request.call_count, 3)
        sleep.assert_called_once_with(5)

    def test_missing_command_is_expected_only_while_verifying_deletion(self):
        azure = Azure.__new__(Azure)
        azure.credential = AzureFake()
        missing = urllib.error.HTTPError(
            "https://management.azure.com/test", 404, "Not found", {}, io.BytesIO(b'{"error":{"code":"NotFound"}}')
        )
        with patch("db.deploy.urllib.request.urlopen", side_effect=missing):
            self.assertIsNone(azure.request("GET", "/test", allow_missing=True))
            with self.assertRaisesRegex(RuntimeError, "HTTP 404"):
                azure.request("GET", "/test")

    def test_incorrect_identity_sid_requires_explicit_repair(self):
        connection = MagicMock()
        connection.__enter__.return_value = connection
        cursor = connection.cursor.return_value
        cursor.execute.return_value = cursor
        cursor.fetchone.return_value = (b"\x00" * 16, "E")
        with patch("infra.grant_access.connect", return_value=connection), self.assertRaisesRegex(
            RuntimeError, "explicit identity repair"
        ):
            grant("api", "30cef2b0-124f-42b7-8d7a-064cfdf05170", False)
        self.assertFalse(any("DROP USER" in call.args[0] for call in cursor.execute.call_args_list))

    def test_explicit_repair_recreates_identity_with_client_sid_and_roles(self):
        connection = MagicMock()
        connection.__enter__.return_value = connection
        cursor = connection.cursor.return_value
        cursor.execute.return_value = cursor
        cursor.fetchone.side_effect = [(b"\x00" * 16, "E"), None]
        client_id = "30cef2b0-124f-42b7-8d7a-064cfdf05170"
        with patch("infra.grant_access.connect", return_value=connection):
            grant("api", client_id, False, repair_sid=True)
        statements = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertIn("DROP USER [api]", statements)
        self.assertIn(f"CREATE USER [api] WITH SID = 0x{uuid.UUID(client_id).bytes_le.hex()}, TYPE = E", statements)
        self.assertIn("ALTER ROLE [db_datawriter] ADD MEMBER [api]", statements)


if __name__ == "__main__":
    unittest.main()
