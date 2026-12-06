"""Keep source dependency checks distinct from runtime OS-image coverage."""

import argparse
import json
from pathlib import Path
import re
import sys

SOURCE = Path(__file__).with_name("source-ref.txt").read_text().strip()
PATCHES = json.loads(Path(__file__).with_name("inputs.json").read_text())["source_patches"]
BROWSER = json.loads(Path(__file__).with_name("browser-inputs.json").read_text())
HEX = re.compile(r"[a-f0-9]{64}")
IMAGE_ID = re.compile(r"sha256:[a-f0-9]{64}")


def _integer(value, minimum=0):
    return type(value) is int and value >= minimum


def _header(bundle):
    if not isinstance(bundle, dict) or type(bundle.get("schema")) is not int or bundle["schema"] != 1:
        return ["Invalid report bundle schema"]
    errors = []
    if bundle.get("source_commit") != SOURCE:
        errors.append("Unexpected source commit")
    if bundle.get("source_patches") != PATCHES:
        errors.append("Missing or different approved source patch identity")
    if bundle.get("published") is not False:
        errors.append("Pilot artifact must not be published")
    if not isinstance(bundle.get("reports"), dict):
        errors.append("Missing report inventory")
    if not isinstance(bundle.get("lock_sha256"), dict):
        errors.append("Missing lockfile identity")
    return errors


def _npm_errors(name, report, status):
    errors = []
    data = report.get("data")
    if not isinstance(data, dict) or data.get("auditReportVersion") != 2 or "error" in data:
        errors.append(f"{name}: invalid npm audit")
        return errors
    metadata = data.get("metadata")
    if not isinstance(metadata, dict):
        errors.append(f"{name}: missing npm metadata")
        return errors
    dependencies = metadata.get("dependencies", {})
    if not isinstance(dependencies, dict) or not _integer(dependencies.get("total"), 1):
        errors.append(f"{name}: no dependency coverage")
    counts = metadata.get("vulnerabilities")
    if not isinstance(counts, dict) or any(
        not _integer(counts.get(key))
        for key in ("info", "low", "moderate", "high", "critical", "total")
    ):
        errors.append(f"{name}: invalid vulnerability counts")
        return errors
    if counts["high"] or counts["critical"]:
        errors.append(f"{name}: HIGH/CRITICAL dependencies")
    if counts["total"] != sum(counts[key] for key in ("info", "low", "moderate", "high", "critical")):
        errors.append(f"{name}: inconsistent vulnerability counts")
    if status not in (0, 1) or (status == 1 and counts["total"] == 0):
        errors.append(f"{name}: audit tool failure")
    return errors


def check_sources(bundle):
    errors = _header(bundle)
    if errors:
        return errors
    for name in ("cargo", "npm_root", "npm_ui"):
        report = bundle["reports"].get(name)
        expected_lock = bundle["lock_sha256"].get(name)
        if not isinstance(report, dict):
            errors.append(f"Missing {name} report")
            continue
        if report.get("source_commit") != SOURCE:
            errors.append(f"{name}: wrong source")
        if not isinstance(expected_lock, str) or not HEX.fullmatch(expected_lock):
            errors.append(f"{name}: invalid lockfile identity")
        if report.get("lock_sha256") != expected_lock:
            errors.append(f"{name}: different lockfile")
        status = report.get("exit_code")
        if not _integer(status):
            errors.append(f"{name}: invalid tool status")
            continue
        if name == "cargo":
            if status != 0:
                errors.append("cargo: advisory check failed")
            if report.get("tool_version") != "cargo-deny 0.19.9":
                errors.append("cargo: unexpected tool version")
            if not _integer(report.get("packages"), 1):
                errors.append("cargo: no dependency inventory")
            diagnostics = report.get("diagnostics")
            if not isinstance(diagnostics, list) or any(
                not isinstance(entry, dict) or not isinstance(entry.get("fields", {}), dict)
                for entry in diagnostics
            ):
                errors.append("cargo: invalid JSON diagnostics")
            elif any(
                entry.get("fields", {}).get("severity") == "error"
                or entry.get("level") == "ERROR"
                for entry in diagnostics
                if isinstance(entry.get("fields", {}), dict)
            ):
                errors.append("cargo: error diagnostic")
            continue
        errors.extend(_npm_errors(name, report, status))
    return errors


def check_reports(bundle):
    errors = check_sources(bundle)
    if not isinstance(bundle, dict):
        return errors
    image_id = bundle.get("image_id")
    if not isinstance(image_id, str) or not IMAGE_ID.fullmatch(image_id):
        errors.append("Missing runtime image identity")
    reports = bundle.get("reports")
    report = reports.get("image") if isinstance(reports, dict) else None
    if not isinstance(report, dict):
        return errors + ["Missing runtime image scan"]
    if type(report.get("exit_code")) is not int or report["exit_code"] != 0:
        errors.append("Runtime scanner failed")
    if report.get("image_id") != image_id:
        errors.append("Runtime scan refers to different image")
    data = report.get("data")
    if not isinstance(data, dict) or data.get("SchemaVersion") != 2:
        return errors + ["Invalid Trivy report"]
    metadata = data.get("Metadata", {})
    if not isinstance(metadata, dict) or metadata.get("ImageID") != image_id:
        errors.append("Trivy image identity mismatch")
    os_metadata = metadata.get("OS", {}) if isinstance(metadata, dict) else {}
    if not isinstance(os_metadata, dict) or not os_metadata.get("Family"):
        errors.append("Runtime OS not detected")
    elif os_metadata.get("EOSL"):
        errors.append("Runtime OS end of life")
    results = data.get("Results")
    if not isinstance(results, list):
        return errors + ["Missing runtime results"]
    if not any(
        isinstance(result, dict) and result.get("Class") == "os-pkgs"
        and isinstance(result.get("Packages"), list) and result["Packages"]
        for result in results
    ):
        errors.append("Runtime OS package coverage missing")
    for result in results:
        if not isinstance(result, dict):
            errors.append("Invalid runtime result")
            continue
        findings = result.get("Vulnerabilities", [])
        if findings is None:
            findings = []
        if not isinstance(findings, list):
            errors.append("Invalid runtime vulnerabilities")
            continue
        for finding in findings:
            if not isinstance(finding, dict) or finding.get("Severity") not in {
                "UNKNOWN", "LOW", "MEDIUM", "HIGH", "CRITICAL",
            }:
                errors.append("Invalid runtime severity")
            elif finding["Severity"] in {"HIGH", "CRITICAL"}:
                errors.append(f"Runtime {finding['Severity']}: {finding.get('VulnerabilityID', '?')}")
    return errors


def check_browser_tools(bundle):
    """Test-only browser image: npm audit gates; its OS scan is recorded, not gated."""
    if not isinstance(bundle, dict) or type(bundle.get("schema")) is not int or bundle["schema"] != 1:
        return ["Invalid browser tools schema"]
    errors = []
    if bundle.get("source_commit") != SOURCE:
        errors.append("Unexpected source commit")
    if bundle.get("inputs") != BROWSER:
        errors.append("Browser inputs differ from approved recipe")
    if bundle.get("published") is not False:
        errors.append("Browser tools must not be published")
    image_id = bundle.get("image_id")
    if not isinstance(image_id, str) or not IMAGE_ID.fullmatch(image_id):
        errors.append("Missing browser image identity")
    reports = bundle.get("reports")
    if not isinstance(reports, dict):
        return errors + ["Missing report inventory"]
    report = reports.get("npm_browser")
    if not isinstance(report, dict):
        errors.append("Missing npm_browser report")
    else:
        if report.get("source_commit") != SOURCE:
            errors.append("npm_browser: wrong source")
        if report.get("lock_sha256") != BROWSER["lock_sha256"]:
            errors.append("npm_browser: different lockfile")
        status = report.get("exit_code")
        if not _integer(status):
            errors.append("npm_browser: invalid tool status")
        else:
            errors.extend(_npm_errors("npm_browser", report, status))
    scan = reports.get("image")
    data = scan.get("data") if isinstance(scan, dict) else None
    if not isinstance(data, dict) or data.get("SchemaVersion") != 2 or scan.get("exit_code") != 0:
        errors.append("Missing browser image scan record")
    elif data.get("Metadata", {}).get("ImageID") != image_id:
        errors.append("Browser image scan refers to different image")
    return errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("report")
    parser.add_argument("--source-only", action="store_true")
    parser.add_argument("--browser-tools", action="store_true")
    args = parser.parse_args()
    try:
        bundle = json.loads(Path(args.report).read_text())
    except (OSError, ValueError) as error:
        parser.exit(1, f"Cannot read report bundle: {error}\n")
    if args.browser_tools:
        errors = check_browser_tools(bundle)
    else:
        errors = check_sources(bundle) if args.source_only else check_reports(bundle)
    if errors:
        parser.exit(1, "\n".join(errors) + "\n")
    if args.browser_tools:
        print("Browser tools npm gate passed; OS findings are recorded only.")
        return
    print("Source dependency gate passed." if args.source_only else
          "Source and runtime gates passed; review remaining findings.")


if __name__ == "__main__":
    main()
