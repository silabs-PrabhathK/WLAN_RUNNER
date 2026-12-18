# WLAN Runner

Created by: Prabhath Kattupalli
Last updated: 18-Dec-2026

WLAN Runner prepares a WLAN 917 milestone and runs Connectivity, Sanity, Regression or a Custom run from one script, for NCP and SoC setups. The same folder can be copied to another PC. Lab targets stay in `runner_config.py`. Secrets stay in `wlan_runner.local.env` on that PC.

## Start

```text
pip install -r requirements.txt
python wlan_runner.py
```

- `python wlan_runner.py --check` prints configuration errors and warnings without starting a run. Add `NCP` or `SoC` to check one product only.
- `python _verify_flow.py` is a local self-check. It does not talk to a setup and it does not launch pytest.

## What you choose

1. Pick an existing milestone, or clone a new one. New folder names use letters, numbers, dots, underscores and hyphens.
2. For an existing `utf_wifi` folder, choose whether to run `git pull`. The folder is left unchanged when you decline.
3. Pick **Connectivity**, **Sanity**, **Regression** or **Custom run**.
4. Pick the product (NCP or SoC) and the setup. Setups, targets, markers and plans come from `runner_config.py`.

Regression then offers the categories of that setup. Run every plan of a category, every category, or enter plan numbers such as `1,3,5-7`. Custom run asks for pasted case ids, stamps a temporary marker on those cases, runs them and removes the marker again.

Once a campaign starts it does not wait for input. A failing prepare step is reported and the run goes on.

**Leaving the script:** every menu has `x  Exit script`, and `x` (or `exit`) works at any prompt, including Y/N questions and the case-id paste. `q` goes back one menu where that is allowed. **Ctrl+C** stops a running command at once, ends everything it started (including the launch and its children), and a running campaign mails its partial results. You may see `Terminate batch job (Y/N)?` for up to 3 seconds, which needs no answer.

The console's QuickEdit mode is switched off while the script runs, because a click inside the window would freeze the output and block Ctrl+C. It is switched back on when the script ends.

## Resources layout

Everything a product needs is kept inside this project, so it runs on any PC. `SoC_Secure` is in the repository, so a new clone already has the secure script, Commander and the keys. `Resources` (tests, test agents, firmware) and `Output` (created files) are git-ignored, so you place the first one on each PC. **Keep this repository private: it holds the signing keys and the script with the MIC and encryption keys.**

```text
Resources\NCP    you place: tests folder, "default" test agents, firmware .rps
Resources\SoC    you place: tests folder, mem_config_3 test agents, firmware .rps
SoC_Secure\      stays as it is (SoC signing only):
                   keys\                  ta_private_key_<id>.pem, m4_private_key_<id>.pem
                   Simplicity Commander\  version 1v15p3b2
                   the secure script      (.txt or .bat)
Output\          created by the script, take what you need from here:
                   <milestone>\<product>_<setup>\
                     manifests\     the manifests of that setup
                     harness\       the harness of that setup
                     secure_files\  secure_*.rps firmware and test agents (SoC)
```

`Resources` is never written to by the script, so it stays as clean as you left it. The firmware names that are expected come from `BUILD_CONFIG` (NCP) and `SOC_BUILD_CONFIG` (SoC) in `runner_config.py`. Missing files are listed per product: when you select a product and setup, only that product's warnings are shown (NCP: firmware, tests folder, `.hex` test agents. SoC: firmware, tests folder, test agents, and also the secure script, Commander and the signing keys of that setup). The startup check shows only the settings shared by both products (mail, Artifactory, Vault, plans).

## Preparing a setup

Before a run the script prepares the milestone in this order:

1. **SoC only: secure files** (`soc_secure.py`). The secure script in `SoC_Secure` is read. The firmware and test agents from `Resources\SoC` are signed with the keys in `SoC_Secure\keys` for the chosen setup and written to `Output\<milestone>\SoC_<setup>\secure_files` as `secure_<name>_<id>.rps`. Commander output is printed with secrets hidden. Newer Commander versions (1.25) refuse to sign the SiWG917 firmware, so the one in `SoC_Secure\Simplicity Commander` is used (override with `SOC_COMMANDER_FOLDER`).
2. **Harness** (`harness_updater.py`). The source is the harness you placed in `Resources\<product>` (the expected harness of the setup), else the previous milestone harness (M101 uses M100), else the newest one this script exported to `Output` for that setup. If none of these exists the harness step stops. Keys that are new in the milestone default harness are added, then `HARNESS_PRECONDITIONS` are applied, and the config wins. The result is written to the milestone and copied to `Output`. `HARNESS_SKIP_KEYS` lists keys that must not be added for a setup.
3. **Manifest**
   - NCP (`ncp_manifest_updater.py`): the default manifest gets the firmware and the `default` test agents. It writes the standard, `_paho` and `_without_fw` manifests.
   - SoC (`soc_manifest_updater.py`): the default manifest gets the secure firmware and the `mem_config_3` test agents (the newest file wins when several fit, so changing names are fine). It writes `manifest_917_soc_<setup>.yaml`, `_PAHO`, `_MEM2` and `manifest_917_soc_secure_<setup>.yaml`. In the secure manifest the firmware and test agent that the test loads (`&secure_firmware_file_anchor`, `&secure_test_agent_file_anchor`) use the generated names, for example `secure_SiWG917-B.2.17.6.0.0.83_845.rps` and `secure_aws_mem_config_3_4k_brd4338a_test_agent_si91x_845.rps`. **Expected manifests:** a file with one of those names in `Resources\SoC` (for example `manifest_917_soc_SoC_Veriwave.yaml`) is used as written instead of being built from the default, and only its firmware name is changed to the current secure firmware. The test agent names inside it must match the names your secure script creates. Names that are not in `Resources\SoC` are built as described above.
4. Firmware (the secure firmware for SoC) and the tests folder are copied into the milestone, then settings, the test agent CLI and the rerun preconditions are applied.

Copies of the manifests and the harness (and the secure files for SoC) are in `Output\<milestone>\<product>_<setup>`, so they can be taken offline without opening the milestone. The script prints that folder at the end of the preparation.

## A plan with its own harness, and files for the manifest folder

A setup in `EXECUTION_CONFIG` can list `"extra_harnesses"` (file names). They are built exactly like the setup harness: the file in `Resources\<product>` is the source, the same preconditions are applied, and a copy goes to `Output`. A plan (or a whole category) then selects one with `"harness": "<file name>"`, and the launch uses `--harness=<that file>` instead of the setup harness. The startup check reports a plan whose harness is not the setup harness or one of its extras. The automatic non-pass rerun keeps each case on the manifest and harness it ran with. `SoC_Veriwave` uses this for the AT commands test file (`harness_example_si917_sdk_SOC_veriwave_at.yaml`).

`"path_harnesses"` on a setup maps a test file to a harness, for every kind of run (sanity, regression, connectivity, custom, rerun). When a run covers a folder holding that file, the folder plan gets `--ignore=<file>` and keeps the setup harness. The file is launched right after it as its own plan with the mapped harness, the same marker and the same manifest. A run on the file (or one of its cases) just uses the mapped harness. With a marker, the file is only launched when it holds a case with that marker, so the cases of `marker_cases.py` decide what runs in it. For `SoC_Veriwave` this is `example_test_package/.../functional/at_wifi_sdk/test_at_commands_support_sdk.py`. Other setups are not affected.

`"manifest_files"` on a setup names files of `Resources\SoC` that must be in the milestone manifest folder (for `SoC_Veriwave`: `at_commands_soc.rps`). Every `.rps` of `Resources\SoC` is copied there anyway; the list only makes the script say so when one is missing.

## Markers

Each product has its own markers (`NCP_SANITY_RUN`, `SOC_REGRESSION_RUN`, ...). `MARKER_CASES` in `marker_cases.py` lists the case ids per marker key (`sanity`, `regression`, `new_deployments`). The key is the same one used in `PYTEST_MARKERS_BY_PRODUCT` in `runner_config.py`, which gives the marker name (`new_deployments` becomes `SOC_NEW_DEPLOYMENTS`). A fresh clone is stamped with every list. Before a Regression run the runner also offers to update the marker of the plans you chose (`regression` for the regression category, `new_deployments` for the SoC_Veriwave category), so a list that was changed is stamped again. Add a new case list under a new key and add the same key to `PYTEST_MARKERS_BY_PRODUCT`.

## Launch, rerun and results

Plans launch `launch_utf_tests.bat` with the setup target and harness, `--pytest_command="pytest ... -m <marker> <path> --manifest ..."`, and `--rerun_failed_tests 1`. After the first pass, every case that is not `passed` is run once more through a temporary custom marker, and the final result of each case is the one reported.

Each run creates `Reports\<run id>\`:

- `runtime.txt` stores the script runtime
- `commands.log` stores every launch command
- numbered plan folders keep a copy of each pytest HTML report
- `<run id>_mail_<time>.html` is the mail body, saved when mail is not sent (see below)

Connectivity and Sanity mail one pytest HTML report on a pass and two on a failure. Regression mails the totals of every plan and does not attach pytest HTML. Runtime is the full script time and is also written to `Logs\sanity_log.txt`.

Mail is sent through Outlook on Windows. If Outlook is not available the reports are kept and the script says that the mail was not sent. If a run is stopped (Ctrl+C or an error), one mail with the partial results and what did not run is sent.

**Send mail: Yes or No.** Before every run (before the rerun question) the script asks `Send mail after this run?`. Yes works as described above. No sends nothing at all (result mail, partial-result mail and error mail) and saves the mail HTML in `Reports\<run id>\` instead, next to the pytest reports. The answer is kept for the automatic rerun of the same run, and is asked again for the next run. If Outlook fails while sending, the mail HTML is saved there too.

## Change a setup or a build

Edit `runner_config.py` for lab data: targets, harness values, firmware names, markers, manifests, plans and mail recipients. Keep `BUILD_DETAILS["firmware"]` and the latest firmware name the same.

Artifactory username and password and the Vault token do not belong in `runner_config.py`. Copy `wlan_runner.local.env.example` to `wlan_runner.local.env` and fill them in. Environment variables with the same names are also accepted. That file is git-ignored.

The optional Pi reboot uses the setup target unless that setup sets `pi_ip`. The login is `pi` / `raspberry` unless the setup sets `pi_user` and `pi_password`, or this PC sets `RASPI_USERNAME` and `RASPI_PASSWORD`.

Leave `WORKSPACE_ROOT` empty to use the folder next to this project. Set it when the milestone clones live somewhere else. If neither place contains milestones, the script asks once and remembers the folder.
