"""A model's confirm argument alone cannot authorize a social post."""

import pytest
from agents import RunContextWrapper

from opencmo.tools.publishers import publish_to_reddit, publish_to_twitter, reply_to_reddit_comment


@pytest.mark.asyncio
@pytest.mark.parametrize("tool", [publish_to_twitter, publish_to_reddit, reply_to_reddit_comment])
async def test_publish_tool_requires_approval_except_for_previews(tool):
    context = RunContextWrapper(context=None)
    for args in ({}, {"confirm": False}):
        assert not await tool.needs_approval(context, args, "preview")

    for confirm in (True, "true", 1, "yes"):
        assert await tool.needs_approval(context, {"confirm": confirm}, "publish")
