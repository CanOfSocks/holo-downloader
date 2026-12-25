# Holo-Downloader (StreamArchiver)

A robust, schedule-based downloader designed for archiving live streams from YouTube channels. While designed primarily for **Hololive** content, it works with any YouTube channel.

The program supports standard streams, members-only content, unarchived (private/deleted) streams, and community posts. It is designed primarily to be used in a Docker container, but works on Windows and Linux (with `livestream_dl` and `ffmpeg` installed).

**[Build on Docker Hub](https://hub.docker.com/r/canofsocks/holo-downloader)**

## Features

* **Comprehensive Archiving**: Downloads video, thumbnail, description, live chat, and `info.json` metadata.
* **Multiple Modes**:
  * **Standard**: Archives upcoming and live streams.
  * **Members Only**: Archives streams from the membership tab (requires cookies).
  * **Unarchived**: Monitors and captures streams that are set to private or deleted immediately after ending (uses "stream recovery" logic).
  * **Community Tab**: Archives community posts and images.


* **Resiliency**: Uses `livestream_dl` (a custom wrapper around `yt-dlp` and `ffmpeg`) to handle stream interruptions and segment merging.
* **Web UI**: A Flask-based interface (port 5000) for desktop and mobile to view active downloads, history, and schedules. Downloads that stop receiving segments are flagged as **stalled** and can be stopped and merged from the UI. Failed downloads show a brief reason in the history (e.g. *Membership*, *Private*, *Processed*), and finished downloads show how many segments could not be downloaded, if any. Times are shown in the browser's timezone. The tables stop refreshing while the browser tab is hidden and refresh as soon as it is shown again.
* **Notifications**: Integrates with Discord Webhooks for status updates (Recording, Done, Error). Messages still queued when the app stops are sent before it exits (see below).
* **Flexible Filtering**: Filter downloads by regex matching on video titles or descriptions.

## Docker Usage

The recommended way to run this application is via Docker. You will need to create a `config.toml`, a temporary folder, a final download folder, and a `cookies.txt` file (if using Members/Unarchived features).

> **Note:** `cookies.txt` holds your YouTube account session; mount it into the container as shown below.
> * The repository includes a blank `cookies.txt` (so `compose.yml` always has a file to mount) and the image contains a blank `/app/cookies.txt`. Docker builds exclude any local `cookies.txt` (`.dockerignore`), so real cookies are never baked into an image.
> * After pasting your cookies into a clone of the repository, run `git update-index --skip-worktree cookies.txt` so git ignores the change and it can't be committed by accident.
> * With `docker run`, create the file on the host **before** the first start (e.g. `touch cookies.txt`). If the mounted file doesn't exist, Docker creates a *directory* with that name instead; the app then logs a warning and continues without cookies.

### Run Command

```bash
docker pull 'canofsocks/holo-downloader:latest'

docker run -d \
  --name='holo-downloader' \
  --cpus=".75" \
  --restart always \
  -e TZ="Europe/London" \
  -e PUID=99 \
  -e PGID=100 \
  -p '10765:5000/tcp' \
  -v '/mnt/holo-downloader/config/config.toml':'/app/config.toml':'rw' \
  -v '/mnt/holo-downloader/temp/':'/app/temp':'rw' \
  -v '/mnt/holo-downloader/Done/':'/app/Done':'rw' \
  -v '/mnt/holo-downloader/config/cookies.txt':'/app/cookies.txt':'rw' \
  'canofsocks/holo-downloader:latest'

```

When the container stops, no new downloads are started, and the running ones are told to stop and given time to close their files; then queued Discord messages are sent. Together this takes at most 8 seconds before the app exits; Docker allows 10 seconds by default (`docker stop -t`, compose `stop_grace_period`). A stopped download is not merged. Downloads and monitors stopped this way are not added to the history: the next channel scan after the restart finds them again.

### Environment Variables

These variables configure the container runtime.

| Variable | Default | Description |
| --- | --- | --- |
| `PUID` | *None* | User ID to run the application as. Maps file permissions on the host. The application runs as root if neither `PUID` nor `PGID` is set. |
| `PGID` | *None* | Group ID to run the application as. Maps file permissions on the host. Defaults to the value of `PUID` if only that is set; `PGID` alone still runs as root, with this group. |
| `TZ` | *None* | Timezone for the container (e.g., `Europe/London`). |
| `PORT` | `5000` | The port the Web UI listens on inside the container. |
| `UMASK` | *None* | Sets the file creation mask (permissions) for downloaded files. |
| `UPDATEYTDLP` | *None* | Update yt-dlp to the latest nightly release on startup when set to `true`. |
| `SECRET_KEY` | `dev-key...` | Secret key for Flask sessions. Change for security in production. |
| `CONFIG_FILE` | `config.toml` | Path of the config file (relative to `/app`). |
| `HISTORY_DB` | `stream_history.db` | Path of the download history database. |
| `DNSCACHE` | *None* | Set to `true` to run a local dnsmasq cache inside the container (optional: `DNSCACHE_SIZE`, `DNSCACHE_MIN_TTL`). |

---

## Configuration (`config.toml`)

Configuration is applied via the `config.toml` file. This file must be mounted to `/app/config.toml` in the container.

### 1. Global Schedules

Define Cron expressions for how often different checks run.
*Format: Minute Hour Day_of_Month Month Day_of_Week*

> **Note:** If a scheduled event is running during the next scheduled run, the new run is skipped. Only one instance of a check runs at a time.

```toml
[cron_schedule]
streams = "*/30 * * * *"          # Check standard streams
members_only = "15,45 * * * *"    # Check members-only tab
unarchived = "45 * * * *"         # Check for unarchived streams
community_posts = "0 0 * * *"     # Check community posts

```

### 2. Channels

Channels are defined by their display name and Channel ID (found in the URL of the channel).

#### Standard Channels

```toml
[channel_ids_to_match]
"Saba" = "UCxsZ6NCzjU_t4YSxQLBcM5A"
"Gawr Gura Ch. hololive-EN" = "UCoSrY_IQQVpmIRZ9Xf-y93g"
"Fauna" = "UCO_aKKYxn4tvrqPjcTzZ6EQ"

```

#### Members Only
*Each channel's members-only playlist (`UUMO...`) is scanned. Requires `cookies.txt` from an account with the channel's membership.*
The value can be a channel ID (`UC...`), one of the channel's playlist IDs (`UU...`, `UUMO...`) or a handle (`@name`), which is looked up once. This list is independent of `[channel_ids_to_match]`; a channel doesn't need to be in both.

> **Note:** `[channel_ids_to_match]` scans the public uploads playlist, which never lists members-only videos. It only picks up a members stream that is still public when it is scanned (e.g. scheduled as public and switched to members-only when it starts); the download then needs cookies with that membership. Add the channel to `[members_only]` to catch every members stream.

```toml
[members_only]
"Saba" = "UCxsZ6NCzjU_t4YSxQLBcM5A"
"Gawr Gura Ch. hololive-EN" = "UCoSrY_IQQVpmIRZ9Xf-y93g"

```

#### Unarchived (Privated) Streams
*Monitors for streams that become unavailable/private immediately after ending.*   
The "unarchived channels" option saves the video stream urls (info.json file) to the temporary directory while the stream is live (or post-live) and refreshes them with yt-dlp every 1 hour 50 minutes. Every 10 minutes a cheap check (one small request to YouTube's oEmbed endpoint, no yt-dlp) looks for the video becoming inaccessible; a suspicious result is confirmed with a full yt-dlp extraction (an extraction reporting the video private or unavailable is checked once more a minute later, as single degraded extractions have reported working streams that way). If a stream becomes inaccessible (privated, deleted, removed...) before the stream URLs expire (about 6 hours after extraction), an attempt to download the stream via livestream_dl's `--recovery` option is triggered using the saved info.json file. If the URL refreshes keep failing (for example rate limiting or YouTube's "confirm you're not a bot" check), it can't be confirmed whether the video was privated, so recovery is started with the saved URLs 30 minutes before they expire rather than letting them go unused. Monitoring continues until the saved info.json is 6 hours old.  
> **Note:** oEmbed also reports an error for videos with embedding disabled. For those videos the cheap check is turned off and only the URL refreshes detect the video being privated.  

> **Warning:** This option should be treated as a last resort option as it is currently unreliable. Streams that are important to you should always be recorded live.

```toml
[unarchived_channel_ids_to_match]
"Gawr Gura Ch. hololive-EN" = "UCoSrY_IQQVpmIRZ9Xf-y93g"

```

### 3. Filtering

Filters allow you to restrict downloads based on REGEX strings.

* **Logic:** If a filter is present, it **will** be used. Filters are **inclusive OR**; if either the title OR description matches the regex, the video is downloaded.
* **Scope:** Filters only apply to `[channel_ids_to_match]`. They are never applied to `[members_only]` (every upcoming or live members stream of those channels is downloaded), to `[unarchived_channel_ids_to_match]` (every stream of those channels is monitored) or to `[community_tab]`.
* **Syntax:** Python `re` library syntax.

```toml
[title_filter]
"UCoSrY_IQQVpmIRZ9Xf-y93g" = "(?i).asmr|unarchive|karaoke|watch-along"

[description_filter]
"UCoSrY_IQQVpmIRZ9Xf-y93g" = ".Calliope."

```

### 4. Webhook

Defines the Discord webhook for notifications.

```toml
[webhook]
url = "https://discord.com/api/webhooks/xxxxxxxxxxxxxxxx/yyyyyyyyyyyyyyyyyyyy"

```

### 5. Download Options

These options control file paths, quality, and processing logic. Place these under `[download_options]`.

#### Output Path Configuration

The `output_path` template follows [yt-dlp output template](https://github.com/yt-dlp/yt-dlp#output-template) rules.

> **Important:** The path requires a depth ≥ 2. The parent folder should be unique to the video to allow easy movement from the `temp` folder to `done` folder.
> * **Bad:** `%(fulltitle)s`
> * **Good:** `%(channel)s/[%(upload_date)s] %(fulltitle)s (%(id)s)/[%(upload_date)s] %(fulltitle)s (%(id)s)`
> 
> 

#### Options Table

| Option | Type | Default | Description |
| --- | --- | --- | --- |
| **Path Options** |  |  |  |
| `output_path` | String | `%(fulltitle)s/%(fulltitle)s` | **Required.** Template for output filename/path. |
| `temp_dir` | String | `/app/temp/` | Directory for active/temporary downloads. |
| `done_dir` | String | `/app/Done/` | Directory for finished standard downloads. |
| `members_dir` | String | `/app/Done/` | Directory for finished members-only downloads. |
| `unarchived_dir` | String | `/app/Done/` | Directory for finished unarchived downloads. |
| `cookies_file` | String | *None* | Path to cookies file (Required for Members/Age-gated). |
| **Quality & Fetching** |  |  |  |
| `video_quality` | String | `bv+ba/best` | Target resolution. Uses [yt-dlp's format selector](https://github.com/yt-dlp/yt-dlp#format-selection) or an alias (`audio_only`, `144p`, `240p`, `360p`, `480p`, `720p`, `720p60`, `1080p`, `1080p60`, `1440p`, `1440p60`, `2160p`, `2160p60`, `best`). |
| `download_threads` | Int | `4` | Threads used by livestream_dl for downloading. |
| `video_fetch_method` | String | `ytdlp` | `ytdlp` (scans channel page) or `json` (uses holo.dev API, Hololive only). |
| `look_ahead` | Int | `48` | Hours into the future to schedule downloads for. A waiting download stops (status "Beyond look-ahead") if the stream is rescheduled further out than this; a later channel scan starts it again once it is within the window. Videos added by hand in the web UI are not limited. |
| `upcoming_wait_for_video_max` | Float | `900` | Maximum seconds between checks of a stream that is past its scheduled start but not live yet (Minimum: 60). Checks start every 60 seconds and slow down the later the stream is (a quarter of the time it is late). Increasing reduces yt-dlp extractions, but can increase the time until recording starts if a livestream starts late. Checks at the maximum are shortened by a random 0-10% so streams don't all get checked at once. |
| `upcoming_recheck_max` | Float | `10800` | Maximum seconds between yt-dlp extractions of a stream waiting for its scheduled start (Minimum: 60). The downloader waits until the scheduled start without extracting, but re-checks at least this often in case the schedule moved. Independent of the channel scan, which also starts the download straight away if it sees the stream live. Checks at the maximum are shortened by a random 0-10% so streams found in the same scan don't all get checked at once. If a check reports a waiting stream as private, or as anything other than upcoming, live or just ended (e.g. no live status at all), it is checked once more a minute later before the download gives up, as single degraded extractions have reported working streams that way. A confirmed unexpected status is shown in the history as *Error* with the reason *Unexpected status*. |
| `proxies` | String | *None* | Proxy URL (e.g., `"http://10.0.1.2:3128"`). |
| `randomise_lists` | Bool | `False` | Randomize channel check order to reduce bot detection patterns. |
| `scan_delay` | Float or `[min, max]` | `[2, 5]` | Seconds to wait before each channel of a channel scan (stream, unarchived and members scans), picked at random between min and max; a single number always waits that long (at most 300 seconds). With many channels, a longer delay helps avoid YouTube's bot check ("Sign in to confirm you're not a bot"), but makes each scan take longer: 136 channels at `[2, 5]` take about 10 minutes. If the bot check blocks a channel, the scan pauses for 60 seconds (120 after a second one in a row); after 3 in a row the rest of that scan is skipped. Videos a blocked channel's listing still showed are used. Instead of an error message per channel, one Discord message per scan lists the blocked channels. The stream, unarchived and members scans also take turns: a scan that is due while another one is running waits for it to finish (shown as *Waiting for another scan* in the web UI). |
| `scan_with_cookies` | Bool | `True` | Send the cookies file when the stream scan lists channels. Listing public channels doesn't need an account, so `false` keeps these requests (and any bot-check flag they cause) away from your account. Members-only streams are still found by the `[members_only]` scan, and the unarchived and members scans, single-video extractions and downloads always use cookies. |
| `ytdlp_options` | String| *None* | A JSON string that will be added to the yt-dlp options for stream URL extraction, and for the single-video extractions of channel scans (where it can also override the scan defaults, e.g. `"sleep_interval_requests": 5` to space out the requests within one extraction more; use `scan_delay` to space out channels). E.g `'{"extractor_args":{"youtubepot-bgutilhttp":{"base_url":["http://bgutil-provider:4416"]}}}'` |
| `new_segment_wait_limit` | Int | 0 | Maximum wait cycles for new segments before stopping download (if end is not detected first). Each cycle is approximately 10 seconds, e.g. 1800 is 18000 seconds (5 hours). 0 waits until the end of the stream is detected. |
| `stall_timeout` | Int | `900` | Seconds without a new downloaded segment (while recording) before a download is marked as stalled in the web UI and a Discord message is sent. |
| `stall_auto_merge` | Int | `0` | Seconds a download can stay stalled before it is automatically stopped and the downloaded segments merged. `0` disables this. |
| `yt_dlp_playlist_limit` | Int | 20 | Number of playlist items to check for a live video |
| **Processing** |  |  |  |
| `mux_file` | Bool | `True` | Merge video/audio into a single file after download. |
| `remux_extension` | String | *None* | Extension to remux final file to (e.g., `mp4`, `mkv`). |
| `keep_ts_files` | Bool | `False` | Keep the raw `.ts` segments after merging. |
| `write_ffmpeg_command` | Bool | `False` | Writes the FFmpeg command used to a text file (debugging). |
| **Metadata & Extras** |  |  |  |
| `video_only` | Bool | `False` | If true, skips chat, thumbnails, and metadata. |
| `download_chat` | Bool | `False` | Download live chat (archived streams). |
| `stop_chat_when_done` | Int | `900` | Seconds to keep downloading live chat after the stream has finished before stopping it (the chat downloaded so far is kept). Prevents hanging if the chat doesn't end. `0` waits until the chat ends. |
| `thumbnail` | Bool | `False` | Download and embed thumbnail. |
| `info_json` | Bool | `False` | Write `info.json` metadata file. |
| `description` | Bool | `False` | Write description to a text file. |
| `clean_info_json` | Bool | `False` | Strip internal metadata from `info.json` to keep it clean. |
| `remove_ip` | Bool | `False` | Remove IP addresses from `info.json`. |
| `clean_urls` | Bool | `False` | Remove transient URLs from `info.json`. |
| **Fallback** |  |  |  |
| `include_dash` | Bool | `False` | Allow DASH formats as a fallback. |
| `include_m3u8` | Bool | `False` | Allow HLS/m3u8 formats as a fallback. |


### 6. Unarchived Specific Options

These apply to the "Unarchived" recorder module.
> **Warning:** Unarchived recovery is currently unreliable. For streams that are important to you, download them live.   
> **Warning:** Cleanup for this function is not perfect. It is recommended to remove files in `unarchived_tempdir` older than 24 hours via an external cron job.

| Option | Type | Default | Description |
| --- | --- | --- | --- |
| `unarchived_tempdir` | String | *Same as temp* | Temp folder specifically for unarchived streams. |
| `unarchived_download_chat` | Bool | `False` | Download live chat in real-time while the stream is live. |
| `unarchived_force_merge` | Bool | `False` | Force FFmpeg merge even if segments are missing. |

### 7. Community Tab Options

Downloads community posts (text and images). The `[community_tab]` list is independent of `[channel_ids_to_match]` and `[members_only]`.

#### Channel Config

```toml
[community_tab]
"Saba" = "UCxsZ6NCzjU_t4YSxQLBcM5A"

```

#### Community Tab Options
```toml
[community_tab_options]
community_dir = "/app/CommunityPosts"        # Output directory
archive_file = "/app/com-tab-archive.txt"    # File tracking downloaded post IDs
cookies_file = "/app/cookies.txt"            # Optional: defaults to cookies_file in [download_options]
save_cookies = true                          # Optional: write refreshed cookies back to the cookies file (default true)

```

Community tab downloads use the cookies file set here, or the `[download_options]` `cookies_file` if none is set (members-only posts need cookies of an account with that membership). The cookies YouTube refreshes during a download are written back to that file, so it stays valid longer; the previous version is kept as `<cookies file>.bak`. This also works when `cookies.txt` is mounted as a single file, as in `compose.yml`. Set `save_cookies = false` to leave the file untouched.

### 8. Logging Options

| Option | Type | Default | Description |
| --- | --- | --- | --- |
| `log_level` | String | `INFO` | Level (DEBUG, VERBOSE, INFO, WARNING, ERROR). A changed level applies from the next check or download, without a restart. |
| `log_file` | String | *None* | Path to write logs to (in addition to the console). Read when the app starts. |
| `log_file_max_size` | Int | *None* | Max size in bytes before log rotation. |
| `log_file_rotate_when` | String | *None* | Rotate the log by time instead of size (Python `TimedRotatingFileHandler` values, e.g. `midnight`, `H`). Ignored if `log_file_max_size` is set. |
| `log_file_keep_backup` | Int | *None* | Number of log backups to keep (default 5 for size rotation, 7 for time rotation). |

All parts of the app write through one shared set of log handlers, so the log file is rotated in one place. Lines from a download start with the video ID, e.g. `[INFO] [dQw4w9WgXcQ] 2026-11-27 12:00:00 - Output file: ...`.

### 9. Torrent & Web UI Options

#### Torrent Creation (currently disabled)
Automatically create torrents after download.

```toml
[torrent_options]
enabled = false
torrentOptions = []              # List of args passed to py3createtorrent

```

#### Web UI Theme

```toml
[webui]
theme = "dark"                   # "light" or "dark"

```

#### Stalled downloads and "Stop & merge"

A download is marked **stalled** when it is recording but no new segments have been downloaded for `stall_timeout` seconds. The web UI shows why:

* *No new segments from YouTube*: the stream is paused, or it ended without the end being detected.
* *Segments are failing to download*: YouTube has newer segments, but they can't be downloaded.
* *yt-dlp is backing off after rate limiting*: URL refreshes are being delayed after rate limiting.

The stalled flag is cleared as soon as a new segment is downloaded again, including after `livestream_dl` restarts a stream (for example when handing a privated stream over to recovery).

**Stop & merge** (⏹️) ends a recording download and merges/moves what has been downloaded so far, as if the stream had ended. It is available for every recording download and highlighted for stalled ones. **Cancel** (🗑️) stops without merging. Waiting downloads also have **Check now** (🔄).

The same data is available as JSON from `/api/active`, `/api/unarchived`, `/api/history` and `/api/scheduler`. Times in the API are ISO 8601 UTC strings. `/api/active` and `/api/unarchived` also include each job's raw livestream_dl `stats`.

The buttons post to these endpoints, which can also be used directly (`<kind>` is `stream` or `unarchived`):

| Endpoint (POST) | Action |
| --- | --- |
| `/actions/add` | Start a download (form field `video_id`: a video ID or URL) |
| `/actions/cancel/<kind>/<video_id>` | Cancel a job |
| `/actions/merge/<kind>/<video_id>` | Stop & merge a recording job |
| `/actions/check/<kind>/<video_id>` | Check a waiting job now |
| `/actions/force_run/<check>-checker` | Run a scheduled check now (`streams`, `unarchived`, `members_only`, `community_posts`) |

> **Note:** The older `/actions/cancel/<video_id>` and `/actions/cancel_unarchived/<video_id>` endpoints have been removed; use `/actions/cancel/<kind>/<video_id>`.

Configuration saved from the web UI is checked to be valid TOML first, then written to a temporary file and swapped in, so nothing reads a half-written file. When `config.toml` is mounted into Docker as a single file (which can't be swapped), or the temporary file can't be created, it is written in place instead. If the write itself fails (e.g. the disk is full), the existing config is left untouched and the web UI shows the error. A swapped-in config keeps the file permissions of the old one (it contains the webhook URL); a config owned by another user is written in place so its owner doesn't change.

---

## Development

A dev image is built from the `dev` branch on every push: `ghcr.io/canofsocks/holo-downloader:dev` (also tagged `dev-<commit>`), for amd64 and arm64. It is built on the `livestream_dl:dev` image.

To run locally (Python 3.13, the version used by the Docker image), with `livestream_dl` cloned into the project folder:

```bash
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt -r livestream_dl/requirements.txt   # .venv\Scripts\pip on Windows
.venv/bin/python web.py --config config.toml
```

Run the offline tests with `.venv/bin/python -m pytest`.

### Project layout

| File | Purpose |
| --- | --- |
| `web.py` | Flask app and entry point (`web:app` for gunicorn). Routes and display formatting only; starts the scheduler on import. |
| `jobs.py` | Active jobs: one thread per download or unarchived monitor, started with `start_job()`, and saving the result to history. |
| `checks.py` | Scheduled checks (`[cron_schedule]`), the stall check and the APScheduler instance. |
| `history.py` | The SQLite history of finished jobs. |
| `base_downloader.py` | Behaviour shared by both job types: waiting for an upcoming stream, channel scan updates, cancel / check now / stop & merge. |
| `downloadVid.py` | `VideoDownloader`: records a live stream with livestream_dl. |
| `unarchived.py` | `UnarchivedDownloader`: saves stream URLs while live and recovers the stream if it is privated. |
| `scan.py` | Channel scanning with yt-dlp: playlist listings, filters, the look-ahead window. |
| `getVids.py`, `getYTDLP.py`, `getJson.py`, `getMembers.py` | The channel scans run by the checks (`video_fetch_method` chooses yt-dlp or holo.dev). |
| `communityPosts.py` | Community tab download (imports `ytct.py` from the [youtube-community-tab dev branch](https://github.com/CanOfSocks/youtube-community-tab/tree/dev); its output goes to the holo-downloader log). |
| `monitor.py` | Stall detection (`StallTracker`). |
| `common.py` | Shared helpers: logging, caches, oEmbed requests, base yt-dlp options. |
| `shutdown.py` | The `kill_all` shutdown event and signal handlers (kept separate so the gunicorn master, which loads `gunicorn.conf.py`, doesn't set up the app's logging). |
| `getConfig.py` | Reading, creating and saving `config.toml`. |
| `discord_web.py` | Discord notifications (queued and sent by one background thread). |
| `lockup_schedule.py` | Reads scheduled start times from yt-dlp's flat playlist listings. |
