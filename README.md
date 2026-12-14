# CheckMK Exchange Queues

A Checkmk extension that monitors **Microsoft Exchange transport queues** by running `Get-Queue` in PowerShell on the Exchange server. It replaces the built-in performance-counter check (`msx_queues`), which can be awkward to get working.

It works on both **Mailbox** and **Edge Transport** servers.

## Features

- One service per queue group, so new next-hop domains don't create new services.
- Queues in **Retry** or **Suspended** state raise an alert, showing the next hop and the last error.
- If `Get-Queue` itself fails, the services go **CRIT** with the error, so you know when the monitoring is broken.
- Per-group defaults that make sense out of the box, which you can override with a rule.
- A metric (`exchange_queue_messages`) so you can graph queue lengths.
- **Agent Bakery support** in the paid editions: the PowerShell plugin is baked into the Windows agent and deployed for you. Raw/Community users deploy it by hand.

## Services

| Service | What it counts | Default WARN / CRIT |
|---|---|---|
| `Exchange Queue Submission` | Submission queue | 100 / 250 messages |
| `Exchange Queue Delivery` | All next-hop delivery queues, added together | 250 / 500 |
| `Exchange Queue Unreachable` | Unreachable queue | 10 / 50 |
| `Exchange Queue Poison` | Poison message queue | 1 / 5 |
| `Exchange Queue Shadow` | Shadow redundancy queues (created only if there are any) | none |

The service summary shows the message count and, for Delivery, how many queues there are. Any queue in Retry or Suspended state is listed in the summary. The service details list every queue that has messages, along with its delivery type, status and last error.

Example:

```
Exchange Queue Delivery   WARN   Messages: 14, Queues: 3, contoso-com.mail.protection.outlook.com: Retry (14 msg)
```

## Requirements

| | |
|---|---|
| Checkmk | 2.3.0p1 or later. Raw/Community works with manual deployment; automatic deployment needs an edition with the Agent Bakery. |
| Exchange | 2013, 2016, 2019 or Subscription Edition (Mailbox or Edge Transport role) |
| Agent | Checkmk Windows agent 2.3 or later, running as LocalSystem (the default) |

## Installation

### 1. Install the package on the Checkmk server

Download the latest `.mkp` from [Releases](../../releases).

**Using the web interface:** Setup › Maintenance › Extension packages › **Upload package**, then activate changes.

**Using the command line** (as the site user):

```bash
mkp add exchange_queues-1.1.0.mkp
mkp enable exchange_queues 1.1.0
cmk -R && omd restart apache
```

### 2. Deploy the agent plugin to each Exchange server

Use **option A** if your edition has the Agent Bakery. On Checkmk Raw/Community, use **option B**.

#### Option A: Agent Bakery (paid editions)

1. Go to **Setup › Agents › Windows, Linux, Solaris, AIX › Agent rules** and open **MS Exchange queues (Windows, PowerShell Get-Queue)**.
2. Create a rule for your Exchange Mailbox and Edge Transport hosts, for example with a host label or a folder condition.
3. Leave **Deployment** on **Deploy the Exchange queues plug-in**. You can change how often it runs and the timeout:

   | Setting | Default | Notes |
   |---|---|---|
   | Run interval (cache age) | 2 minutes | Minimum 60 seconds |
   | Timeout | 90 seconds | |

   The plugin always runs asynchronously, so a slow snap-in load never holds up the agent.
4. Activate changes, **bake agents**, then update the agents on those hosts (automatic updates, or install the new package).

To exclude a host that a broader rule would otherwise match, add a rule set to **Do not deploy the Exchange queues plug-in**.

#### Option B: Manual deployment (Raw/Community, or hosts without baked agents)

1. Download `exchange_queues.ps1` from **Setup › Agents › Windows files** in Checkmk. You can also take it from [`package/agents/windows/plugins/`](package/agents/windows/plugins/exchange_queues.ps1) in this repo.
2. Copy it to `C:\ProgramData\checkmk\agent\plugins\`.
3. Make the plugin run **asynchronously**. Loading the Exchange management snap-in takes 5–20 seconds, which is too slow to run on every agent poll. Add this to `C:\ProgramData\checkmk\agent\check_mk.user.yml`:

   ```yaml
   plugins:
     enabled: yes
     execution:
       - pattern: $CUSTOM_PLUGINS_PATH$\exchange_queues.ps1
         async: yes
         cache_age: 120
         timeout: 90
         run: yes
   ```

4. Restart the agent:

   ```powershell
   Restart-Service CheckMkService
   ```

### 3. Discover the services

Run a service discovery on the Exchange hosts (or `cmk -IIv --detect-plugins=exchange_queues <host>`), then activate changes. The first results can take one agent cycle to appear, because the plugin runs asynchronously.

## Configuration

### Check levels

**Setup › Service monitoring rules › Applications › MS Exchange queues (PowerShell Get-Queue)**

| Option | Default |
|---|---|
| Upper levels for queued messages | Defaults per group, from the table above |
| State if a queue is in Retry | WARN |
| State if a queue is Suspended | WARN |

Use the rule's **Queue group** condition (`Submission`, `Delivery`, `Unreachable`, `Poison` or `Shadow`) to set different levels for each group. If a rule doesn't set levels, the defaults for that group still apply.

### Agent deployment (Agent Bakery)

**Setup › Agents › Windows, Linux, Solaris, AIX › Agent rules › MS Exchange queues (Windows, PowerShell Get-Queue)**. See [Option A](#option-a-agent-bakery-paid-editions) above.

## Testing and troubleshooting

**Run the plugin by hand** on the Exchange server, in an elevated PowerShell window:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File C:\ProgramData\checkmk\agent\plugins\exchange_queues.ps1
```

You should see something like this:

```
<<<exchange_queues:sep(124)>>>
STATUS|OK|EXCH01
QUEUE|EXCH01\Submission|Undefined|Ready|0||
QUEUE|EXCH01\Poison|Undefined|Ready|0||
QUEUE|EXCH01\Unreachable|Unreachable|Ready|0||
QUEUE|EXCH01\12|SmartHostConnectorDelivery|Ready|0|contoso-com.mail.protection.outlook.com|
```

**Check what Checkmk receives**, on the Checkmk server:

```bash
cmk -d <host> | grep -A20 exchange_queues          # raw agent output
cmk -v --detect-plugins=exchange_queues <host>      # run the check
```

| Symptom | Likely cause |
|---|---|
| No `exchange_queues` section at all | The plugin isn't in the plugins folder, or the async cache hasn't filled yet. Wait one `cache_age`, or check the agent log in `C:\ProgramData\checkmk\agent\log\`. |
| `Get-Queue failed: No Exchange management snap-in is registered` | The Exchange Management Tools aren't installed on this host. |
| `Get-Queue failed: ...` with any other error | The MSExchangeTransport service is stopped or the transport layer isn't responding. The error text comes straight from Exchange. |
| Section appears now and then, but often missing | The plugin is timing out. Raise `timeout` and make sure `async: yes` is set. |

## Repository layout

```
package/
  manifest.json                               package metadata (name, version, description …)
  cmk_addons_plugins/exchange_queues/
    agent_based/exchange_queues.py            section parser and check plugin (cmk.agent_based.v2)
    rulesets/exchange_queues.py               rule set (cmk.rulesets.v1)
    graphing/exchange_queues.py               metric definition (cmk.graphing.v1)
  agents/windows/plugins/exchange_queues.ps1  Windows agent plugin
  cmk_addons_plugins/exchange_queues/rulesets/agent_config_exchange_queues.py
                                              Agent Bakery rule (cmk.rulesets.v1 AgentConfig)
  lib/python3/cmk/base/cee/plugins/bakery/exchange_queues.py
                                              Agent Bakery plugin (bakery API v1)
scripts/build_mkp.py                          builds the .mkp without needing a Checkmk site
.github/workflows/build.yml                   CI build; publishes a release on version tags
```

The folders under `package/` match the Checkmk package parts. `cmk_addons_plugins/` is installed to `~/local/lib/python3/cmk_addons/plugins/`, `agents/` to `~/local/share/check_mk/agents/`, and `lib/` to `~/local/lib/`. On Raw/Community the bakery plugin is installed but never loaded, so it does no harm.

## Building and releasing

Build locally (Python 3.10+, no other dependencies):

```bash
python3 scripts/build_mkp.py                 # uses the version in package/manifest.json
python3 scripts/build_mkp.py --version 1.1.0
```

The output goes to `dist/`.

To publish a release, push a version tag. The workflow builds the `.mkp` and attaches it to a GitHub release:

```bash
git tag v1.1.0
git push origin v1.1.0
```

Every push to `main` also builds the package and keeps it as a workflow artifact.

## How it works

The agent plugin loads `Microsoft.Exchange.Management.PowerShell.SnapIn` (falling back to `...E2010`) and runs `Get-Queue -ResultSize Unlimited`. It prints one pipe-separated line per queue. Queues are sorted into groups based on their identity:

- `SERVER\Submission`, `SERVER\Unreachable` and `SERVER\Poison` are their own groups.
- `SERVER\Shadow\N`, or any queue with the `ShadowRedundancy` delivery type, goes in the Shadow group.
- Everything else counts as Delivery.

The plugin loads the snap-in directly, as LocalSystem, rather than using remote PowerShell. That means it doesn't depend on IIS or the PowerShell virtual directory, and works the same on Edge servers, which aren't joined to the domain.
