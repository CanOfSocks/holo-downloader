"""Channel scan of members-only playlists (requires cookies of an account with the memberships)."""
import logging
from typing import Container, Optional

import common
import discord_web
import scan
from getConfig import ConfigHandler


def main(output, config: Optional[ConfigHandler] = None, logger: Optional[logging.Logger] = None,
         active_ids: Container[str] = ()) -> None:
    """Scan each configured members-only playlist and put matching DiscoveredVideos on `output`."""
    config = config or ConfigHandler()
    logger = logger or common.initialize_logging(config, "getMembers")

    pacer = scan.ChannelScanPacer("Members scan", len(config.members_only), config, logger)
    for channel_name, channel_id in config.members_only.items():
        # Space out the requests made with the account's cookies. Returns False straight away if
        # the application is shutting down.
        if not pacer.wait():
            return
        try:
            logger.debug(f"Looking for membership streams for: {channel_name} ({channel_id})")
            # Title/description filters are keyed by channel and meant for the channel's public
            # streams, so they aren't applied here: every members stream of the channel is wanted
            videos = scan.get_upcoming_or_live_videos(channel_id, config, tab="membership", passed_logger=logger,
                                                      active_ids=active_ids, apply_filters=False)
        except Exception as e:
            if scan.is_bot_check(e):
                if isinstance(e, scan.ChannelBlocked):
                    # The listing worked, so the videos found before the bot check are used
                    scan.put_all(output, e.videos)
                if pacer.bot_check(channel_name, e):
                    continue
                return
            pacer.channel_done()
            logger.exception(f"Error fetching membership streams for {channel_name}. Check cookies.")
            discord_web.notify(channel_id, "membership-error", message=str(e)[-500:], config=config)
            continue
        pacer.channel_done()
        scan.put_all(output, videos)
    pacer.finish()
