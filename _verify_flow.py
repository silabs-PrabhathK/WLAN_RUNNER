"""Checks command shape, report rollup, and the single final report."""

import os
import shutil
import tempfile
import time

import wlan_runner
from runner_config import BUILD_DETAILS, EXECUTION_CONFIG, PYTEST_MARKERS, REGRESSION_PLANS
from mail_reporter import counts_from_reports, generate_html, parse_report


def write_html(path, passed=0, failed=0, errors=0, harness="harness_example_ncp_si917_sdk_23A.yaml"):
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(
            "9 passed 9 failed firmware 1711.2.17.5.0.0.50 "
            f'<span class="passed">{passed} passed</span>'
            f'<span class="failed">{failed} failed</span>'
            f'<span class="error">{errors} errors</span>'
            f" harness={harness}"
        )


def main():
    sanity_plan = wlan_runner.materialize_plan(None, {
        "name": "sanity",
        "path": "example_test_package/sqa_test_suites_wifi_sdk_3/wlan_standalone/functional",
        "marker": "sanity",
        "extra_args": "--continue-on-collection-errors",
        "manifest": "manifest_917_ncp.yaml",
    })
    command = wlan_runner.launch_command_for("23A", sanity_plan)
    assert "--target=10.207.18.52" in command
    assert "harness_example_ncp_si917_sdk_23A.yaml" in command
    assert f"-m {PYTEST_MARKERS['sanity']}" in command
    assert "--continue-on-collection-errors" in command
    assert "/app/manifest/manifest_917_ncp.yaml" in command

    command_b = wlan_runner.build_launch_command(
        "23B",
        wlan_runner.build_pytest_command(
            REGRESSION_PLANS["23B"]["regression"]["plans"][0]["path"],
            PYTEST_MARKERS["regression"],
        ),
        REGRESSION_PLANS["23B"]["regression"]["default_manifest"],
    )
    assert "--target=10.207.18.66" in command_b
    assert "test_http_server_sdk.py" in command_b
    assert f"-m {PYTEST_MARKERS['regression']}" in command_b
    assert "manifest_917_ncp_without_fw.yaml" in command_b

    open_box = wlan_runner.materialize_plan(
        REGRESSION_PLANS["23A"]["open_box"],
        REGRESSION_PLANS["23A"]["open_box"]["plans"][0],
    )
    open_command = wlan_runner.launch_command_for("23A", open_box)
    assert " -m " not in open_command
    assert "test_wifi_sdk_scan_type_extended_enabled_in_China_region_c662089" in open_command

    firmware = wlan_runner.materialize_plan(
        REGRESSION_PLANS["23B"]["regression"],
        next(
            plan for plan in REGRESSION_PLANS["23B"]["regression"]["plans"]
            if plan["name"] == "https_otaf"
        ),
    )
    firmware_command = wlan_runner.launch_command_for("23B", firmware)
    assert f"-m {PYTEST_MARKERS['regression']}" in firmware_command
    assert "/app/manifest/manifest_917_ncp.yaml" in firmware_command

    common = wlan_runner.materialize_plan(
        REGRESSION_PLANS["23B"]["common"],
        next(
            plan for plan in REGRESSION_PLANS["23B"]["common"]["plans"]
            if plan["name"] == "wifi_sntp_common"
        ),
    )
    assert common["marker"] is None
    common_marked = wlan_runner.materialize_plan(
        REGRESSION_PLANS["23B"]["common"],
        next(
            plan for plan in REGRESSION_PLANS["23B"]["common"]["plans"]
            if plan["name"] == "http_https_get_post_common"
        ),
    )
    assert common_marked["marker"] == PYTEST_MARKERS["regression"]
    assert common_marked["manifest"] == "manifest_917_ncp_without_fw.yaml"

    assert {"regression", "open_box", "stress"} <= set(REGRESSION_PLANS["23A"])
    assert {"regression", "common"} <= set(REGRESSION_PLANS["23B"])
    assert REGRESSION_PLANS["23A"]["regression"]["plans"]
    assert REGRESSION_PLANS["23A"]["open_box"]["plans"]
    assert REGRESSION_PLANS["23A"]["stress"]["plans"]
    assert REGRESSION_PLANS["23B"]["regression"]["plans"]
    assert REGRESSION_PLANS["23B"]["common"]["plans"]
    assert EXECUTION_CONFIG["23A"]["target_ip"] == "10.207.18.52"
    assert EXECUTION_CONFIG["23B"]["target_ip"] == "10.207.18.66"
    assert wlan_runner.parse_plan_selection("1,3,5-7", 10) == [0, 2, 4, 5, 6]
    assert wlan_runner.git_branch_for("M99") == "release/milestone99"
    assert wlan_runner.valid_milestone_name("M99")
    assert not wlan_runner.valid_milestone_name("M99;calc")
    assert wlan_runner.format_duration(3723) == "1h 02m 03s"
    errors, warnings = wlan_runner.collect_config_findings()
    assert errors == [], errors
    assert isinstance(warnings, list)

    os.environ.pop("ARTIFACTORY_USERNAME", None)
    os.environ.pop("ARTIFACTORY_PASSWORD", None)
    wlan_runner.load_local_env()
    username, password = wlan_runner.artifactory_credentials()
    assert username
    assert password
    for setup, categories in REGRESSION_PLANS.items():
        for category in categories.values():
            for plan in category["plans"]:
                ready = wlan_runner.materialize_plan(category, plan)
                command = wlan_runner.launch_command_for(setup, ready)
                assert f"--target={EXECUTION_CONFIG[setup]['target_ip']}" in command
                # a plan may name its own harness (listed in extra_harnesses)
                expected_harness = ready.get("harness") or EXECUTION_CONFIG[setup]["harness"]
                assert f"--harness={expected_harness}" in command
                if ready.get("harness"):
                    assert ready["harness"] in EXECUTION_CONFIG[setup].get("extra_harnesses", [])
                assert ready["manifest"] in command
                assert plan["path"] in command
                if ready["marker"]:
                    assert f"-m {ready['marker']}" in command
                else:
                    assert " -m " not in command

    root = tempfile.mkdtemp()
    try:
        wlan_runner.CURRENT_SETUP = "23A"
        wlan_runner.CURRENT_PRODUCT = "NCP"
        wlan_runner.CURRENT_TEST_TYPE = "Regression"
        wlan_runner.CURRENT_CATEGORY = "regression"
        wlan_runner.CURRENT_CATEGORY_LABEL = "Regression (Closed Env)"
        wlan_runner.CURRENT_RUN_ID = "23A_Regression_regression_test"
        wlan_runner.CURRENT_TEST_NODE = None
        wlan_runner.SCRIPT_STARTED_AT = time.time() - 125

        reports_dir = os.path.join(root, "raw")
        os.makedirs(reports_dir)
        first = os.path.join(
            reports_dir,
            "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa-functional~dhcp_and_dns~"
            "test_dhcp_sdk.py-pytest-report.html",
        )
        second = os.path.join(
            reports_dir,
            "bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb-functional~dhcp_and_dns~"
            "test_dhcp_sdk.py-pytest-report.html",
        )
        third = os.path.join(
            reports_dir,
            "cccccccc-cccc-cccc-cccc-cccccccccccc-functional~http_https~"
            "test_https_get_sdk.py-pytest-report.html",
        )
        write_html(first, failed=2)
        write_html(second, passed=5)
        write_html(third, failed=1, errors=1)
        # Set explicit times. Some file systems store coarse mtimes, which made
        # two reports tie and changed which one counted as the latest.
        base_time = time.time() - 60
        for offset, path in enumerate((first, second, third)):
            os.utime(path, (base_time + offset, base_time + offset))

        summary = wlan_runner.aggregate_run_results([first, second, third])
        assert summary["passed"] == 5, summary
        assert summary["failed"] == 1, summary
        assert summary["errors"] == 1, summary
        assert len(summary["plan_rows"]) == 2, summary["plan_rows"]
        assert summary["firmware"] == BUILD_DETAILS["firmware"]
        assert "1711" not in summary["firmware"]

        parsed = parse_report(second)
        assert parsed["passed"] == 5, parsed
        assert parsed["failed"] == 0, parsed
        assert parsed["firmware"] == BUILD_DETAILS["firmware"]
        assert parsed["setup"] == "23A"
        assert "harness_example_ncp_si917_sdk_23A.yaml" in parsed["harness"]

        wlan_runner.enrich_summary(summary, [second, third])
        assert "m" in summary["runtime"] or "s" in summary["runtime"]
        html = generate_html(summary)
        assert "WLAN 917 REGRESSION REPORT" in html
        assert "Runtime" in html
        assert summary["runtime"] in html
        assert "test_dhcp_sdk.py" in html
        assert "test_https_get_sdk.py" in html

        mailed = counts_from_reports([first, second])
        assert mailed["passed"] == 5, mailed
        assert mailed["failed"] == 2, mailed
        assert mailed["total"] == 7, mailed

        passed_only = wlan_runner.select_mail_attachments([second])
        assert passed_only == [second]

        failed_run = wlan_runner.select_mail_attachments([first, second, third])
        assert len(failed_run) == 2
        assert third in failed_run
        assert first in failed_run

        early = os.path.join(
            reports_dir,
            "dddddddd-dddd-dddd-dddd-dddddddddddd-functional~early~test_early_sdk.py-pytest-report.html",
        )
        late = os.path.join(
            reports_dir,
            "eeeeeeee-eeee-eeee-eeee-eeeeeeeeeeee-functional~early~test_early_sdk.py-pytest-report.html",
        )
        write_html(early, passed=4, failed=4)
        write_html(late, passed=1)
        os.utime(early, (base_time + 10, base_time + 10))
        os.utime(late, (base_time + 11, base_time + 11))
        rolled = wlan_runner.aggregate_run_results([early, late])
        assert rolled["passed"] == 1, rolled
        assert rolled["failed"] == 0, rolled

        soc = os.path.join(
            reports_dir,
            "ffffffff-ffff-ffff-ffff-ffffffffffff-soc-pytest-report.html",
        )
        write_html(soc, passed=1, harness="harness_example_si917_sdk_8B_PDU_2RASPI.yaml")
        wlan_runner.CURRENT_SETUP = "8B"
        wlan_runner.CURRENT_TEST_NODE = None
        wlan_runner.CURRENT_RUN_START = time.time() - 30
        wlan_runner.CURRENT_REPORT_SNAPSHOT = {}
        assert wlan_runner.report_belongs_to_current_run(soc)
        wlan_runner.CURRENT_SETUP = "23A"
        assert not wlan_runner.report_belongs_to_current_run(soc)

        # Send mail Yes / No: No must not mail and must save the mail HTML
        import mail_reporter
        sent = []
        real_send_mail = mail_reporter.send_mail
        mail_reporter.send_mail = lambda *args, **kwargs: sent.append(args) or True
        try:
            mail_folder = os.path.join(root, "mailcheck")
            mail_summary = {"runtime": "1s", "passed": 1, "failed": 0, "errors": 0, "total": 1,
                            "status": "PASSED", "plan_rows": [], "run_id": "chk_run"}
            wlan_runner.CURRENT_TEST_TYPE = "Sanity"
            wlan_runner.SEND_MAIL = False
            wlan_runner.send_result_mail(mail_summary, [soc], mail_folder)
            assert not sent, "mail was sent although Send mail = No"
            saved = [n for n in os.listdir(mail_folder) if n.endswith(".html")]
            assert len(saved) == 1 and saved[0].startswith("chk_run_mail_"), saved
            time.sleep(1.1)
            wlan_runner.SEND_MAIL = True
            wlan_runner.send_result_mail(mail_summary, [soc], mail_folder)
            assert len(sent) == 1
            assert len([n for n in os.listdir(mail_folder) if n.endswith(".html")]) == 1
            time.sleep(1.1)

            def broken_send(*args, **kwargs):
                raise RuntimeError("no outlook")

            mail_reporter.send_mail = broken_send
            wlan_runner.send_result_mail(mail_summary, [soc], mail_folder)
            assert len([n for n in os.listdir(mail_folder) if n.endswith(".html")]) == 2
        finally:
            mail_reporter.send_mail = real_send_mail
            wlan_runner.SEND_MAIL = True

        # SoC_Veriwave: the AT file runs on its own with the AT harness
        at_file = next(iter(EXECUTION_CONFIG["SoC_Veriwave"]["path_harnesses"]))
        at_harness = EXECUTION_CONFIG["SoC_Veriwave"]["path_harnesses"][at_file]
        functional = at_file.split("/at_wifi_sdk/")[0]
        wlan_runner.WORKSPACE = root
        wlan_runner.CURRENT_MILESTONE = "M96"
        test_file = os.path.join(wlan_runner.utf_wifi_path("M96"), *at_file.split("/"))
        os.makedirs(os.path.dirname(test_file), exist_ok=True)
        with open(test_file, "w", encoding="utf-8") as handle:
            handle.write("import pytest\n@pytest.mark.SOC_NEW_DEPLOYMENTS\ndef test_a_c1():\n    pass\n")
        base = {"name": "p", "path": functional, "marker": "SOC_NEW_DEPLOYMENTS", "extra_args": None,
                "manifest": "m.yaml", "harness": None}
        split = wlan_runner.split_plans_by_path_harness("SoC_Veriwave", [base])
        assert [p["harness"] for p in split] == [None, at_harness], split
        assert f"--ignore={at_file}" in split[0]["extra_args"]
        assert split[1]["path"] == at_file and split[1]["marker"] == "SOC_NEW_DEPLOYMENTS"
        assert len(wlan_runner.split_plans_by_path_harness("8B", [base])) == 1
        with open(test_file, "w", encoding="utf-8") as handle:
            handle.write("def test_a_c1():\n    pass\n")
        assert len(wlan_runner.split_plans_by_path_harness("SoC_Veriwave", [base])) == 1

        print("ALL CHECKS PASSED")
    finally:
        shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    main()
