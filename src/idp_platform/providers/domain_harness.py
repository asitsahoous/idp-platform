"""Static providers for registered deterministic local domain fixtures."""

from idp_platform.contracts.domain import DomainHarness
from idp_platform.domains.registry import DomainBinding, load_element_cell
from idp_platform.fixtures.declarative import DeclarativeFixtureHarness
from idp_platform.fixtures.trade_finance.bill_of_lading import BillOfLadingFixtureHarness


def create_domain_harness(binding: DomainBinding) -> DomainHarness:
    if binding.harness_id == "trade_finance.bill_of_lading.v1":
        return BillOfLadingFixtureHarness(
            load_element_cell(binding, "Table").executor_config,
            load_element_cell(binding, "Derived").executor_config,
            load_element_cell(binding, "Presence").executor_config,
        )
    if binding.harness_id == "declarative.fixture.v1":
        return DeclarativeFixtureHarness(binding.element_contract)
    raise LookupError(f"Unknown registered domain harness: {binding.harness_id}")
