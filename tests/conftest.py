def pytest_html_report_title(report):
    report.title = "Email Service Test Report"

def pytest_configure(config):
    # Attach extra metadata to the HTML report if the plugin is available
    metadata = getattr(config, "_metadata", None)
    if isinstance(metadata, dict):
        metadata["Service"] = "email-service"
        metadata["Environment"] = "local"
        metadata["Python"] = config._metadata.get("Python") if hasattr(config, "_metadata") else None