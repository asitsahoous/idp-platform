"""Static providers for registered deterministic local domain fixtures."""

from idp_platform.contracts.domain import DomainHarness
from idp_platform.fixtures.trade_finance.bill_of_lading import BillOfLadingFixtureHarness


def create_domain_harness(harness_id: str) -> DomainHarness:
    if harness_id == "trade_finance.bill_of_lading.v1":
        return BillOfLadingFixtureHarness()
    if harness_id == "insurance.certificate_of_insurance.v1":
        from idp_platform.fixtures.insurance.certificate_of_insurance import CertificateOfInsuranceFixtureHarness
        return CertificateOfInsuranceFixtureHarness()
    raise LookupError(f"Unknown registered domain harness: {harness_id}")
