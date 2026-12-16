"""Setup screens."""

from typing import Any

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult

from .const import DOMAIN


class SmartGroceriesConfigFlow(ConfigFlow, domain=DOMAIN):
    """Add Smart Groceries itself. Stores are added to it afterwards."""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for confirmation, since there is nothing to fill in."""
        if user_input is None:
            return self.async_show_form(step_id="user")
        return self.async_create_entry(title="Smart Groceries", data={})
