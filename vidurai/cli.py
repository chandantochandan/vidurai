#!/usr/bin/env python3
"""
Vidurai CLI Tool
Standalone command-line interface for memory management
v2.2.0 - Phase 7 (Lazy Loading Refactor)

Usage:
    vidurai --help
    vidurai stats --project /path/to/project
    vidurai recall --query "authentication" --limit 10
    vidurai recall --query "auth" --audience developer
    vidurai context --query "how does login work"
    vidurai context --query "auth" --audience manager
    vidurai recent --hours 24
    vidurai export --format json --output memories.json
    vidurai server --port 8765
    vidurai clear --project /path/to/project

विस्मृति भी विद्या है — "Forgetting too is knowledge"

LAZY LOADING: All heavy imports (vidurai.storage, vidurai.core, pandas, duckdb)
are deferred to inside functions to ensure CLI startup < 0.5s.
"""

import click
import json
import os
import sys
import subprocess
import time
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional, Tuple

from vidurai.config import VIDURAI_HOME

# Version - hardcoded to avoid vidurai/__init__.py heavy loading
# This MUST match vidurai/__version__.py
__version__ = "3.0.0b1"


# ============================================================================
# LAZY LOADING HELPERS
# These functions check availability without importing heavy modules
# ============================================================================

def _check_psutil():
    """Check if psutil is available (lazy)."""
    try:
        import psutil
        return True
    except ImportError:
        return False

def _get_psutil():
    """Get psutil module (lazy import)."""
    import psutil
    return psutil

def _check_tabulate():
    """Check if tabulate is available (lazy)."""
    try:
        import tabulate
        return True
    except ImportError:
        return False


def _check_event_bus():
    """Check if event bus is available (lazy)."""
    try:
        from vidurai.core.event_bus import publish_event
        return True
    except ImportError:
        return False


def _check_mcp_installer():
    """Check if MCP installer is available (lazy)."""
    try:
        from vidurai.integrations.mcp import check_mcp_status, install_mcp_server
        return True
    except ImportError:
        return False


def _check_hints_available():
    """Check if hints are available (lazy)."""
    try:
        from vidurai.core.proactive_hints import HintGenerator
        return True
    except ImportError:
        return False


def _check_sf_v2_available():
    """Check if SF-V2 components are available (lazy)."""
    try:
        from vidurai.core.memory_pin_manager import MemoryPinManager
        return True
    except ImportError:
        return False


@click.group()
@click.version_option(version=__version__, prog_name='Vidurai')
def cli():
    """
    🧠 Vidurai - Persistent AI Memory Layer

    Vidurai is an intelligent memory system that captures, classifies,
    and recalls project context for AI-powered development.

    Examples:
        vidurai stats                          # Show memory statistics
        vidurai recall --query "auth bug"      # Search memories
        vidurai context                        # Get AI-ready context
        vidurai recent --hours 24              # Show recent activity
        vidurai server                         # Start MCP server
    """
    pass


@cli.command("install-launcher")
def install_launcher():
    """Install the personal ``vidurai`` command for new ordinary zsh shells."""
    from vidurai.launcher import install_user_launcher
    result = install_user_launcher()
    click.echo(f"Installed {result['launcher']}")
    click.echo(f"Added an idempotent PATH entry to {result['profile']}")


@cli.command("runtime-identity")
def runtime_identity():
    """Print the loaded CLI module path for launcher/runtime verification."""
    click.echo(str(Path(__file__).resolve()))


# ============================================================================
# Phase 7.1: Daemon Process Management (start/stop/status)
# ============================================================================

# Constants for daemon management
PID_FILE = VIDURAI_HOME / "daemon.pid"
LOG_FILE = VIDURAI_HOME / "vidurai.log"


def _ensure_vidurai_home():
    """Ensure ~/.vidurai directory exists"""
    VIDURAI_HOME.mkdir(parents=True, exist_ok=True)


def _is_daemon_running() -> Tuple[bool, Optional[int]]:
    """
    Check if daemon is actually running (Stale Lock Rule).

    Returns:
        (is_running, pid) - tuple of running status and PID (if found)
    """
    if not _check_psutil():
        # Fallback: just check if PID file exists
        if PID_FILE.exists():
            try:
                pid = int(PID_FILE.read_text().strip())
                return True, pid
            except (ValueError, OSError):
                return False, None
        return False, None

    if not PID_FILE.exists():
        return False, None

    # Lazy import psutil only when needed
    psutil = _get_psutil()

    try:
        pid = int(PID_FILE.read_text().strip())

        # Stale Lock Rule: Verify process exists AND is a Python/vidurai process
        if not psutil.pid_exists(pid):
            # Stale PID file - process doesn't exist
            PID_FILE.unlink(missing_ok=True)
            return False, None

        proc = psutil.Process(pid)
        proc_name = proc.name().lower()

        # Check if it's a Python process (could be python, python3, etc.)
        if 'python' not in proc_name and 'vidurai' not in proc_name:
            # PID belongs to a different process - stale lock
            PID_FILE.unlink(missing_ok=True)
            return False, None

        return True, pid

    except (ValueError, OSError, psutil.NoSuchProcess, psutil.AccessDenied):
        # Clean up invalid PID file
        PID_FILE.unlink(missing_ok=True)
        return False, None


@cli.command()
def start():
    """Start the Vidurai Guardian daemon (background service).

    The daemon provides:
    - IPC server for VS Code extension communication
    - File watching and context mediation
    - Memory bridge for AI hints

    Examples:
        vidurai start                 # Start daemon
        vidurai status                # Check if running
        vidurai stop                  # Stop daemon
    """
    if not _check_psutil():
        click.echo("❌ psutil not installed. Run: pip install psutil>=5.9.0", err=True)
        sys.exit(1)

    # Lazy import psutil
    psutil = _get_psutil()

    _ensure_vidurai_home()

    # Check if already running
    is_running, existing_pid = _is_daemon_running()
    if is_running:
        click.echo(f"⚠️  Vidurai Guardian already running (PID: {existing_pid})")
        click.echo(f"   Use 'vidurai status' to check, 'vidurai stop' to stop.")
        return

    click.echo("🚀 Starting Vidurai Guardian daemon...")

    # Prepare log file
    log_file = open(LOG_FILE, 'a')

    # Platform-specific process detachment
    if sys.platform == 'win32':
        # Windows: Use CREATE_NO_WINDOW to prevent terminal popup
        # CREATE_NEW_PROCESS_GROUP for signal isolation
        creationflags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
        proc = subprocess.Popen(
            [sys.executable, "-m", "vidurai.daemon"],
            stdout=log_file,
            stderr=log_file,
            stdin=subprocess.DEVNULL,
            creationflags=creationflags,
        )
    else:
        # POSIX (Mac/Linux): Use start_new_session=True to detach from terminal
        proc = subprocess.Popen(
            [sys.executable, "-m", "vidurai.daemon"],
            stdout=log_file,
            stderr=log_file,
            stdin=subprocess.DEVNULL,
            start_new_session=True,
        )

    # Write PID file
    PID_FILE.write_text(str(proc.pid))

    # Brief wait to check if process started successfully
    time.sleep(0.5)

    # Verify it's still running
    if psutil.pid_exists(proc.pid):
        click.echo(f"✅ Vidurai Guardian started (PID: {proc.pid})")
        click.echo(f"   Log file: {LOG_FILE}")
        click.echo(f"   Use 'vidurai status' to check health.")
    else:
        click.echo("❌ Daemon failed to start. Check log file:", err=True)
        click.echo(f"   {LOG_FILE}", err=True)
        PID_FILE.unlink(missing_ok=True)
        sys.exit(1)


@cli.command()
def stop():
    """Stop the Vidurai Guardian daemon.

    Gracefully terminates the daemon process. If it doesn't respond
    within 2 seconds, force kills it.

    Examples:
        vidurai stop                  # Stop daemon
        vidurai status                # Verify stopped
    """
    if not _check_psutil():
        click.echo("❌ psutil not installed. Run: pip install psutil>=5.9.0", err=True)
        sys.exit(1)

    # Lazy import psutil
    psutil = _get_psutil()

    is_running, pid = _is_daemon_running()

    if not is_running:
        # Human Control is a separate loopback-only service, not the Guardian
        # daemon.  Give the founder the same single-command clean stop path.
        from vidurai.human_control_server import CONTROL_PID_FILE
        if CONTROL_PID_FILE.exists():
            try:
                control_pid = int(CONTROL_PID_FILE.read_text().strip())
                control = psutil.Process(control_pid)
                control.terminate()
                control.wait(timeout=2)
                click.echo("✅ Vidurai Human Control stopped.")
            except (ValueError, psutil.NoSuchProcess):
                click.echo("⚪ Vidurai Human Control is not running.")
            except psutil.TimeoutExpired:
                control.kill()
                click.echo("✅ Vidurai Human Control stopped.")
            finally:
                CONTROL_PID_FILE.unlink(missing_ok=True)
            return
        click.echo("⚪ Vidurai Guardian is not running.")
        # Clean up stale PID file if exists
        PID_FILE.unlink(missing_ok=True)
        return

    click.echo(f"🛑 Stopping Vidurai Guardian (PID: {pid})...")

    try:
        proc = psutil.Process(pid)

        # Safety check: Verify it's a Python/vidurai process
        proc_name = proc.name().lower()
        if 'python' not in proc_name and 'vidurai' not in proc_name:
            click.echo(f"⚠️  PID {pid} is not a Vidurai process ({proc_name}). Cleaning up.", err=True)
            PID_FILE.unlink(missing_ok=True)
            return

        # Graceful termination
        proc.terminate()

        # Wait up to 2 seconds for graceful shutdown
        try:
            proc.wait(timeout=2)
            click.echo("✅ Vidurai Guardian stopped gracefully.")
        except psutil.TimeoutExpired:
            # Force kill if still alive
            click.echo("⚠️  Daemon not responding. Force killing...")
            proc.kill()
            proc.wait(timeout=1)
            click.echo("✅ Vidurai Guardian force stopped.")

    except psutil.NoSuchProcess:
        click.echo("⚠️  Process already terminated.")
    except psutil.AccessDenied:
        click.echo(f"❌ Permission denied to stop PID {pid}.", err=True)
        click.echo("   Try: sudo vidurai stop", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"❌ Error stopping daemon: {e}", err=True)
        sys.exit(1)
    finally:
        # Always clean up PID file
        PID_FILE.unlink(missing_ok=True)


@cli.command()
@click.argument('project', required=False)
@click.option('--json', 'as_json', is_flag=True, help='Show the Maintainer projection as JSON.')
@click.option('--verbose', is_flag=True, help='Include the evidence-boundary explanation.')
def status(project, as_json, verbose):
    """Show Vidurai Guardian daemon status.

    Displays:
    - Running status (🟢 Running / ⚪ Stopped)
    - Process ID (PID)
    - Memory usage
    - Uptime

    Examples:
        vidurai status                # Check daemon status
    """
    if project:
        from vidurai.storage.database import MemoryDatabase
        from vidurai.core.maintainer import MaintainerService, render_snapshot
        snapshot = MaintainerService(MemoryDatabase()).snapshot(project)
        click.echo(json.dumps(snapshot, indent=2, ensure_ascii=False) if as_json else render_snapshot(snapshot, verbose=verbose))
        return

    if as_json or verbose:
        raise click.UsageError('--json and --verbose require a project, for example: vidurai status ikhalsa')

    is_running, pid = _is_daemon_running()

    if not is_running:
        click.echo("⚪ Vidurai Guardian: Stopped")
        click.echo(f"   Start with: vidurai start")
        return

    click.echo(f"🟢 Vidurai Guardian: Running (PID: {pid})")

    # Show additional info if psutil available
    if _check_psutil():
        psutil = _get_psutil()
        try:
            proc = psutil.Process(pid)

            # Memory usage
            mem_info = proc.memory_info()
            mem_mb = mem_info.rss / (1024 * 1024)
            click.echo(f"   Memory: {mem_mb:.1f} MB")

            # Uptime
            create_time = datetime.fromtimestamp(proc.create_time())
            uptime = datetime.now() - create_time
            hours, remainder = divmod(int(uptime.total_seconds()), 3600)
            minutes, seconds = divmod(remainder, 60)
            click.echo(f"   Uptime: {hours}h {minutes}m {seconds}s")

            # CPU usage (requires small delay for accurate reading)
            cpu_percent = proc.cpu_percent(interval=0.1)
            click.echo(f"   CPU: {cpu_percent:.1f}%")

        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    click.echo(f"   Log: {LOG_FILE}")
    click.echo(f"   PID file: {PID_FILE}")


@cli.command('projects')
@click.option('--json', 'as_json', is_flag=True, help='Show detailed project data as JSON.')
@click.option('--verbose', is_flag=True, help='Include evidence-boundary explanations.')
def projects(as_json, verbose):
    """Show the founder-facing dashboard for maintained projects."""
    from vidurai.storage.database import MemoryDatabase
    from vidurai.core.maintainer import MaintainerService, render_snapshot

    snapshots = MaintainerService(MemoryDatabase()).projects()
    if as_json:
        click.echo(json.dumps(snapshots, indent=2, ensure_ascii=False))
        return
    if not snapshots:
        click.echo('No maintained projects are registered.')
        return
    for index, snapshot in enumerate(snapshots):
        if index:
            click.echo()
        click.echo(render_snapshot(snapshot, verbose=verbose))


@cli.command('continue')
@click.argument('project')
@click.option('--json', 'as_json', is_flag=True, help='Show the continuation capsule as JSON.')
def continue_project(project, as_json):
    """Produce a compact, model-neutral continuation capsule."""
    from vidurai.storage.database import MemoryDatabase
    from vidurai.core.maintainer import MaintainerService, render_continuation

    capsule = MaintainerService(MemoryDatabase()).continuation(project)
    click.echo(json.dumps(capsule, indent=2, ensure_ascii=False) if as_json else render_continuation(capsule))


@cli.command('control')
@click.option('--no-open', is_flag=True, help='Do not open the local Human Control page automatically.')
def human_control(no_open):
    """Open the loopback-only founder Human Control surface."""
    from vidurai.human_control_server import run
    run(open_browser=not no_open)


@cli.command('next')
@click.option('--json', 'as_json', is_flag=True, help='Show detailed next actions as JSON.')
def next_actions(as_json):
    """Show active, blocked, and founder-attention work across projects."""
    from vidurai.storage.database import MemoryDatabase
    from vidurai.core.maintainer import MaintainerService

    items = MaintainerService(MemoryDatabase()).next_actions()
    if as_json:
        click.echo(json.dumps(items, indent=2, ensure_ascii=False))
        return
    for item in items:
        click.echo(f"{item['project']} — {item['health'].replace('_', ' ').upper()}")
        click.echo(f"  Next: {item['next_action']}")
        if item['human_attention'] != 'None':
            click.echo(f"  Human attention: {item['human_attention']}")


@cli.command('reconcile')
@click.argument('project')
@click.option('--confirm', is_flag=True, help='Record the observed repository state as a working baseline, not accepted truth.')
@click.option('--yes', 'assume_yes', is_flag=True, help='Confirm non-interactively; intended for explicit automation and tests.')
@click.option('--json', 'as_json', is_flag=True, help='Show detailed reconciliation data as JSON.')
def reconcile_project(project, confirm, assume_yes, as_json):
    """Inspect repository evidence and optionally record a non-acceptance working baseline."""
    from vidurai.storage.database import MemoryDatabase
    from vidurai.core.maintainer import MaintainerService

    service = MaintainerService(MemoryDatabase())
    preview = service.reconcile(project)
    if preview['status'] == 'blocked':
        if as_json:
            click.echo(json.dumps(preview, indent=2, ensure_ascii=False))
        else:
            click.echo(f"{preview['project']} — BLOCKED")
            click.echo(preview['repository_identity']['reason'])
        return
    if not confirm:
        if as_json:
            click.echo(json.dumps(preview, indent=2, ensure_ascii=False))
        else:
            evidence = preview['repository_evidence']
            click.echo(f"{preview['project']} repository reconciliation — preview")
            if evidence.get('git_repository'):
                click.echo(f"Branch: {evidence['branch']} at {(evidence['head'] or '')[:12]}")
                click.echo(f"Uncommitted changes: {evidence['changed_file_count']}")
                if evidence.get('commits_since_baseline') is not None:
                    click.echo(f"Commits since working baseline: {evidence['commits_since_baseline']}")
                if evidence.get('changed_files'):
                    click.echo('Relevant changed files: ' + ', '.join(evidence['changed_files'][:6]))
            click.echo('This is repository evidence only; it does not change accepted project truth.')
            click.echo('Use --confirm to record this as the working baseline.')
        return
    if not assume_yes and not click.confirm('Use this repository state as the current WORKING baseline?', default=True):
        click.echo('Reconciliation not recorded.')
        return
    recorded = service.reconcile(project, confirm=True)
    click.echo(json.dumps(recorded, indent=2, ensure_ascii=False) if as_json else 'Working baseline recorded. Accepted project truth is unchanged.')


@cli.command()
@click.option('--lines', '-n', default=50, help='Number of lines to show.')
@click.option('--follow', '-f', is_flag=True, help='Follow log output (like tail -f).')
def logs(lines, follow):
    """Show or follow the Vidurai daemon logs.

    Displays recent log entries from the daemon. Use --follow to
    continuously monitor new log entries in real-time.

    Examples:
        vidurai logs                  # Show last 50 lines
        vidurai logs -n 100           # Show last 100 lines
        vidurai logs -f               # Follow logs (Ctrl+C to stop)
        vidurai logs -n 20 -f         # Show last 20 then follow
    """
    from collections import deque

    if not LOG_FILE.exists():
        click.echo(f"⚠️  No log file found at {LOG_FILE}")
        click.echo("   Start the daemon first: vidurai start")
        return

    click.echo(f"📜 Log file: {LOG_FILE}")
    click.echo(f"   Showing last {lines} lines...")
    click.echo("-" * 60)

    with open(LOG_FILE, 'r', encoding='utf-8', errors='replace') as f:
        # Read last N lines efficiently using deque
        last_lines = deque(f, maxlen=lines)
        for line in last_lines:
            click.echo(line.rstrip())

        # Follow mode (like tail -f)
        if follow:
            click.echo("-" * 60)
            click.echo("📡 Following logs (Ctrl+C to stop)...")
            try:
                while True:
                    line = f.readline()
                    if line:
                        click.echo(line.rstrip())
                    else:
                        time.sleep(0.1)
            except KeyboardInterrupt:
                click.echo("\n🛑 Stopped following logs.")


@cli.command()
@click.option('--project', default='.', help='Project path (default: current directory)')
@click.option('--query', help='Search query to filter memories')
@click.option('--limit', default=10, help='Maximum results to show')
@click.option('--min-salience', type=click.Choice(['CRITICAL', 'HIGH', 'MEDIUM', 'LOW', 'NOISE']),
              default='MEDIUM', help='Minimum salience level')
@click.option('--audience', type=click.Choice(['developer', 'ai', 'manager', 'personal']),
              help='Audience perspective for gists (Phase 5: Multi-Audience)')
def recall(project, query, limit, min_salience, audience):
    """Recall memories from project database"""
    # [CTO Mandate] Canonicalize path to prevent split-brain projects
    project = os.path.abspath(project)
    try:
        # Lazy import to fix NameError
        from vidurai.storage.database import MemoryDatabase, SalienceLevel
        
        db = MemoryDatabase()
        salience = SalienceLevel[min_salience]

        # Smart Query Sanitization: Extract keywords for intersection search
        keywords = None
        if query:
            from vidurai.vismriti_memory import STOP_WORDS
            import re
            tokens = re.split(r'[\s\-_.,;:!?"\'/\\()[\]{}]+', query.lower())
            keywords = [t for t in tokens if t and t not in STOP_WORDS and len(t) > 1]
            if not keywords:
                keywords = [query]  # Fallback if everything was a stop word

        memories = db.recall_memories(
            project_path=project,
            query=query,
            min_salience=salience,
            limit=limit,
            keywords=keywords  # Pass sanitized keywords for intersection search
        )

        if not memories:
            click.echo("No memories found matching your criteria")
            return

        # Phase 5: Enrich with audience-specific gists if requested
        if audience:
            for mem in memories:
                try:
                    audience_gists = db.get_audience_gists(mem['id'], audiences=[audience])
                    if audience in audience_gists:
                        mem['display_gist'] = audience_gists[audience]
                    else:
                        mem['display_gist'] = mem['gist']
                except Exception:
                    mem['display_gist'] = mem['gist']
        else:
            for mem in memories:
                mem['display_gist'] = mem['gist']

        audience_label = f" ({audience} view)" if audience else ""
        click.echo(f"\n🧠 Found {len(memories)} memories{audience_label}\n")

        # Phase 6: Publish CLI recall event
        EVENT_BUS_AVAILABLE = _check_event_bus()
        if EVENT_BUS_AVAILABLE:
            try:
                from vidurai.core.event_bus import publish_event
                publish_event(
                    "cli.recall",
                    source="cli",
                    project_path=project,
                    query=query or "all",
                    memory_count=len(memories),
                    min_salience=min_salience,
                    audience=audience
                )
            except Exception:
                pass  # Silent fail for event publishing

        TABULATE_AVAILABLE = _check_tabulate()
        if TABULATE_AVAILABLE:
            # Pretty table output
            from tabulate import tabulate
            table = []
            for mem in memories:
                gist = mem['display_gist'][:60] + '...' if len(mem['display_gist']) > 60 else mem['display_gist']
                file_path = mem.get('file_path', 'N/A')
                if file_path and len(file_path) > 30:
                    file_path = '...' + file_path[-27:]

                created = datetime.fromisoformat(mem['created_at'])
                age_days = (datetime.now() - created).days

                table.append([
                    _get_salience_icon(mem['salience']),
                    gist,
                    file_path,
                    f"{age_days}d ago"
                ])

            click.echo(tabulate(table, headers=['', 'Gist', 'File', 'Age'], tablefmt='simple'))
        else:
            # Fallback simple output
            for i, mem in enumerate(memories, 1):
                click.echo(f"{i}. [{mem['salience']}] {mem['display_gist']}")
                if mem.get('file_path'):
                    click.echo(f"   File: {mem['file_path']}")
                click.echo(f"   Created: {mem['created_at'][:10]}\n")

    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option('--project', default='.', help='Project path (default: current directory)')
@click.option('--query', help='Context query to filter relevant memories')
@click.option('--max-tokens', default=2000, help='Maximum tokens in output')
@click.option('--budget', type=click.Choice(['small', 'medium', 'large']), default='medium',
              help='Canonical ContextCompiler budget tier (small=1000, medium=2500, large=6000)')
@click.option('--audience', type=click.Choice(['developer', 'ai', 'manager', 'personal']),
              help='Audience perspective for gists (Phase 5: Multi-Audience)')
@click.option('--show-hints/--no-hints', default=True, help='Show proactive hints (Phase 6.6)')
@click.option('--max-hints', default=3, help='Maximum number of hints to display')
def context(project, query, max_tokens, budget, audience, show_hints, max_hints):
    """Get formatted context for AI tools (Claude Code, ChatGPT, etc.)"""
    # [CTO Mandate] Canonicalize path to prevent split-brain projects
    project = os.path.abspath(project)
    try:
        from vidurai.storage.database import MemoryDatabase
        from vidurai.daemon.capsules.compiler import ContextCompiler

        db = MemoryDatabase()
        compiled = ContextCompiler(db).compile(
            project_path=project,
            query=query or "",
            budget=budget,
            max_tokens=max_tokens,
        )
        ctx = compiled.to_markdown()

        click.echo(ctx)

        # Phase 6.6: Show proactive hints
        HINTS_AVAILABLE = _check_hints_available()
        if show_hints and HINTS_AVAILABLE:
            try:
                from vidurai.core.proactive_hints import ProactiveHintEngine
                from vidurai.core.episode_builder import EpisodeBuilder
                
                builder = EpisodeBuilder()
                hint_engine = ProactiveHintEngine(builder)
                
                # Get recent episodes and generate hints
                episodes = builder.get_closed_episodes(limit=10)
                if episodes:
                    recent_episode = episodes[0]
                    hints = hint_engine.generate_hints_for_episode(recent_episode)
                    
                    if hints[:max_hints]:
                        click.echo("\n💡 Proactive Hints:")
                        for hint in hints[:max_hints]:
                            click.echo(f"  • [{hint.hint_type}] {hint.title} (confidence: {hint.confidence:.2f})")
                            
            except Exception as e:
                # Silent fail for hints - don't break context display
                click.echo(f"\n⚠️  Hints unavailable: {e}", err=True)

        # Phase 6: Publish CLI context event
        EVENT_BUS_AVAILABLE = _check_event_bus()
        if EVENT_BUS_AVAILABLE:
            try:
                from vidurai.core.event_bus import publish_event
                publish_event(
                    "cli.context",
                    source="cli",
                    project_path=project,
                    query=query or "all",
                    max_tokens=max_tokens,
                    audience=audience,
                    context_length=len(ctx)
                )
            except Exception:
                pass  # Silent fail for event publishing

    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option('--project', default='.', help='Project path (default: current directory)')
def stats(project):
    """Show memory statistics for a project"""
    # [CTO Mandate] Canonicalize path to prevent split-brain projects
    project = os.path.abspath(project)
    try:
        # Lazy import
        from vidurai.storage.database import MemoryDatabase
        
        db = MemoryDatabase()
        stats_data = db.get_statistics(project)

        project_name = Path(project).resolve().name

        click.echo("\n" + "=" * 60)
        click.echo(f"📊 Memory Statistics - {project_name}")
        click.echo("=" * 60)
        click.echo(f"Total memories: {stats_data['total']}")

        if stats_data['by_salience']:
            click.echo("\nBy Salience:")
            for salience in ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW', 'NOISE']:
                count = stats_data['by_salience'].get(salience, 0)
                if count > 0:
                    icon = _get_salience_icon(salience)
                    click.echo(f"  {icon} {salience:8s} {count:4d}")

        if stats_data['by_type']:
            click.echo("\nBy Type:")
            for event_type, count in sorted(stats_data['by_type'].items()):
                click.echo(f"  {event_type:15s} {count:4d}")

        click.echo("=" * 60 + "\n")

    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option('--project', default='.', help='Project path (default: current directory)')
@click.option('--hours', default=24, help='Hours to look back')
@click.option('--limit', default=20, help='Maximum results')
def recent(project, hours, limit):
    """Show recent development activity"""
    # [CTO Mandate] Canonicalize path to prevent split-brain projects
    project = os.path.abspath(project)
    try:
        # Lazy import
        from vidurai.storage.database import MemoryDatabase
        
        db = MemoryDatabase()
        memories = db.get_recent_activity(project, hours=hours, limit=limit)

        if not memories:
            click.echo(f"No activity in the last {hours} hours")
            return

        click.echo(f"\n🕐 Recent Activity (last {hours}h)\n")
        click.echo("=" * 70)

        for mem in memories:
            created = datetime.fromisoformat(mem['created_at'])
            time_ago = _format_time_ago(created)

            icon = _get_salience_icon(mem['salience'])
            click.echo(f"\n{icon} {mem['gist']}")

            if mem.get('file_path'):
                click.echo(f"   📄 File: {mem['file_path']}")

            click.echo(f"   🕒 {time_ago}")

        click.echo("\n" + "=" * 70 + "\n")

    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option('--project', default='.', help='Project path (default: current directory)')
@click.option('--format', type=click.Choice(['json', 'text', 'sql']), default='json',
              help='Export format')
@click.option('--output', type=click.Path(), help='Output file (default: stdout)')
@click.option('--limit', default=10000, help='Maximum memories to export')
def export(project, format, output, limit):
    """Export project memories"""
    # [CTO Mandate] Canonicalize path to prevent split-brain projects
    project = os.path.abspath(project)
    try:
        # Lazy import
        from vidurai.storage.database import MemoryDatabase, SalienceLevel
        
        db = MemoryDatabase()

        if format == 'json':
            memories = db.recall_memories(
                project_path=project,
                min_salience=SalienceLevel.NOISE,
                limit=limit
            )

            # Convert datetime objects to strings for JSON serialization
            for mem in memories:
                if 'created_at' in mem and isinstance(mem['created_at'], datetime):
                    mem['created_at'] = mem['created_at'].isoformat()

            data = json.dumps(memories, indent=2)

            if output:
                Path(output).write_text(data)
                click.echo(f"✅ Exported {len(memories)} memories to {output}")
            else:
                click.echo(data)

        elif format == 'text':
            memories = db.recall_memories(
                project_path=project,
                min_salience=SalienceLevel.NOISE,
                limit=limit
            )

            output_lines = []
            for mem in memories:
                output_lines.append(f"[{mem['salience']}] {mem['gist']}")
                if mem.get('file_path'):
                    output_lines.append(f"  File: {mem['file_path']}")
                output_lines.append(f"  Created: {mem['created_at']}")
                output_lines.append("")

            text = "\n".join(output_lines)

            if output:
                Path(output).write_text(text)
                click.echo(f"✅ Exported {len(memories)} memories to {output}")
            else:
                click.echo(text)

        elif format == 'sql':
            click.echo(f"Database location: {db.db_path}")
            click.echo("\nTo export as SQL, use:")
            click.echo(f"  sqlite3 {db.db_path} .dump > backup.sql")
            click.echo("\nOr browse interactively:")
            click.echo(f"  sqlite3 {db.db_path}")

    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option('--host', default='localhost', help='Host to bind to')
@click.option('--port', default=8765, help='Port to listen on')
@click.option('--allow-all-origins', is_flag=True, help='⚠️  Disable CORS (dev only)')
def server(host, port, allow_all_origins):
    """Start MCP server for AI tool integration"""
    try:
        from vidurai.mcp_server import start_mcp_server

        click.echo("Starting Vidurai MCP Server...")
        click.echo(f"Host: {host}:{port}")

        if allow_all_origins:
            click.echo("⚠️  CORS restrictions DISABLED (development mode)")

        start_mcp_server(host=host, port=port, allow_all_origins=allow_all_origins)

    except KeyboardInterrupt:
        click.echo("\n\n👋 Server stopped")
    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)


# ============================================================================
# Sprint 1: The Connector - MCP Installation Commands
# ============================================================================

@cli.command('mcp-install')
@click.option('--dry-run', is_flag=True, help='Show what would be done without modifying files')
@click.option('--status', is_flag=True, help='Show current MCP installation status')
def mcp_install(dry_run, status):
    """Install Vidurai as MCP server for Claude Desktop (Sprint 1)

    This command configures Claude Desktop to use Vidurai as an MCP
    (Model Context Protocol) server, enabling persistent memory integration.

    Examples:
        vidurai mcp-install              # Install MCP server
        vidurai mcp-install --dry-run    # Preview changes
        vidurai mcp-install --status     # Check current status
    """
    MCP_INSTALLER_AVAILABLE = _check_mcp_installer()
    if not MCP_INSTALLER_AVAILABLE:
        click.echo("❌ MCP installer not available. Check installation.", err=True)
        sys.exit(1)

    try:
        # Lazy import MCP functions
        from vidurai.integrations.mcp import check_mcp_status, install_mcp_server
        
        if status:
            # Show current status
            status_info = check_mcp_status()
            click.echo("\n🔌 MCP Installation Status\n")
            click.echo(f"  Config path: {status_info['config_path']}")
            click.echo(f"  Config exists: {'Yes' if status_info['config_exists'] else 'No'}")
            click.echo(f"  Vidurai installed: {'Yes' if status_info['vidurai_installed'] else 'No'}")

            if status_info['vidurai_installed']:
                click.echo(f"  Vidurai config: {json.dumps(status_info['vidurai_config'], indent=4)}")

            if status_info['other_servers']:
                click.echo(f"  Other MCP servers: {', '.join(status_info['other_servers'])}")

            if 'error' in status_info:
                click.echo(f"  Error: {status_info['error']}", err=True)
            return

        # Perform installation
        success, message = install_mcp_server(dry_run=dry_run)

        if success:
            if not dry_run:
                click.echo("\n✅ Installation complete!")
                click.echo("   Restart Claude Desktop to activate Vidurai memory.")
        else:
            click.echo(f"\n❌ Installation failed: {message}", err=True)
            sys.exit(1)

    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)


@cli.command('get-context-json')
@click.option('--project', default='.', help='Project path (default: current directory)')
@click.option('--query', help='Context query to filter relevant memories')
@click.option('--max-tokens', default=2000, help='Maximum tokens in output')
@click.option('--budget', type=click.Choice(['small', 'medium', 'large']), default='medium',
              help='Canonical ContextCompiler budget tier (small=1000, medium=2500, large=6000)')
@click.option('--audience', type=click.Choice(['developer', 'ai', 'manager', 'personal']),
              help='Audience perspective for gists')
def get_context_json(project, query, max_tokens, budget, audience):
    """Get project context as JSON (stdout only, for piping)

    This command outputs ONLY valid JSON to stdout, making it suitable
    for piping to other tools or parsing programmatically.

    All status messages and logs go to stderr.

    Examples:
        vidurai get-context-json                          # Get context as JSON
        vidurai get-context-json --query "auth" | jq .    # Pipe to jq
        vidurai get-context-json --project /path/to/proj  # Specific project
    """
    # [CTO Mandate] Canonicalize path to prevent split-brain projects
    project = os.path.abspath(project)
    try:
        # All informational output goes to stderr
        print(f"[Vidurai] Fetching context for: {project}", file=sys.stderr)
        if query:
            print(f"[Vidurai] Query filter: {query}", file=sys.stderr)

        from vidurai.storage.database import MemoryDatabase
        from vidurai.daemon.capsules.compiler import ContextCompiler

        db = MemoryDatabase()
        compiled = ContextCompiler(db).compile(
            project_path=project,
            query=query or "",
            budget=budget,
            max_tokens=max_tokens,
        )
        ctx = compiled.to_markdown()

        # Build JSON output
        output = {
            "project": str(Path(project).resolve()),
            "query": query,
            "audience": audience,
            "budget": compiled.budget_tier,
            "max_tokens": max_tokens,
            "content_hash": compiled.content_hash,
            "context": ctx,
            "compiled_context": compiled.to_dict(),
            "timestamp": datetime.now().isoformat(),
            "version": __version__
        }

        # ONLY valid JSON to stdout
        print(json.dumps(output, indent=2, ensure_ascii=False))

        # Phase 6: Publish CLI event (to stderr implicitly via logger)
        EVENT_BUS_AVAILABLE = _check_event_bus()
        if EVENT_BUS_AVAILABLE:
            try:
                from vidurai.core.event_bus import publish_event
                publish_event(
                    "cli.get_context_json",
                    source="cli",
                    project_path=project,
                    query=query or "all",
                    max_tokens=max_tokens,
                    audience=audience,
                    context_length=len(ctx)
                )
            except Exception:
                pass  # Silent fail for event publishing

    except Exception as e:
        # Error output as JSON to stdout for consistency
        error_output = {
            "error": str(e),
            "project": str(Path(project).resolve()),
            "timestamp": datetime.now().isoformat(),
            "version": __version__
        }
        print(json.dumps(error_output, indent=2, ensure_ascii=False))
        print(f"[Vidurai] Error: {e}", file=sys.stderr)
        sys.exit(1)


# ============================================================================
# Sprint 2: Knowledge Ingestion - "Ghost in the Shell"
# ============================================================================

@cli.command()
@click.argument('file_path', type=click.Path(exists=True))
@click.option('--type', 'source_type', default='auto',
              type=click.Choice(['auto', 'openai', 'anthropic', 'gemini']),
              help='Source type: openai, anthropic, gemini, or auto-detect')
@click.option('--project', default='.', help='Project path for storage')
@click.option('--dry-run', is_flag=True, help='Preview without storing')
@click.option('--preview', is_flag=True, help='Show first 5 events and exit')
@click.option('--skip-system', is_flag=True, help='Skip system messages')
def ingest(file_path, source_type, project, dry_run, preview, skip_system):
    """Ingest historical AI conversations (Ghost in the Shell).

    Import your ChatGPT, Claude, or Gemini conversation history into Vidurai
    with original timestamps preserved and PII automatically sanitized.

    Supports large files (>500MB) via streaming - never loads full file into memory.

    Examples:
        vidurai ingest conversations.json                    # Auto-detect format
        vidurai ingest history.json --type anthropic         # Explicit format
        vidurai ingest export.json --preview                 # Preview first events
        vidurai ingest export.json --dry-run                 # Count without storing
        vidurai ingest export.json --project /my/project     # Store to specific project
    """
    project = os.path.abspath(project)

    try:
        from vidurai.core.ingestion.manager import IngestionManager
    except ImportError:
        click.echo("❌ This feature requires optional ingestion dependencies.", err=True)
        click.echo("   Install them with: pip install \"vidurai[ingestion]\"", err=True)
        sys.exit(1)

    file_path = Path(file_path)
    file_size_mb = file_path.stat().st_size / (1024 * 1024)

    click.echo(f"\n📥 Vidurai Knowledge Ingestion", err=True)
    click.echo(f"   File: {file_path.name} ({file_size_mb:.1f} MB)", err=True)
    click.echo(f"   Type: {source_type}", err=True)
    click.echo(f"   Project: {Path(project).resolve()}", err=True)

    if dry_run:
        click.echo(f"   Mode: DRY RUN (no storage)", err=True)

    try:
        manager = IngestionManager(project_path=project)

        # Preview mode - just show first events
        if preview:
            click.echo(f"\n📋 Preview (first 5 events):\n", err=True)
            events = manager.preview_file(str(file_path), source_type, max_events=5)

            if not events:
                click.echo("   No events found or could not parse file.", err=True)
                return

            for i, event in enumerate(events, 1):
                click.echo(f"   [{i}] {event['role'].upper()} @ {event['timestamp'][:19]}", err=True)
                if event.get('conversation_title'):
                    click.echo(f"       Conversation: {event['conversation_title']}", err=True)
                click.echo(f"       {event['content']}", err=True)
                click.echo("", err=True)

            click.echo(f"   Use 'vidurai ingest {file_path}' to import all events.", err=True)
            return

        # Build skip roles list
        skip_roles = []
        if skip_system:
            skip_roles.append('system')

        # Progress tracking
        last_update = [0]  # Use list for closure mutation

        def progress_callback(count: int, message: str):
            # Update every 100 events or when significant progress
            if count - last_update[0] >= 100:
                if TQDM_AVAILABLE:
                    # tqdm handles its own output
                    pass
                else:
                    click.echo(f"   Processed {count} events...", err=True)
                last_update[0] = count

        manager.progress_callback = progress_callback

        # Process file
        click.echo(f"\n🔄 Processing...", err=True)

        if TQDM_AVAILABLE and not dry_run:
            # Use tqdm progress bar (estimates based on file size)
            # Rough estimate: 1KB per event on average
            estimated_events = int(file_size_mb * 1024)  # ~1KB per event

            with tqdm(total=estimated_events, desc="Ingesting", unit="events",
                      file=sys.stderr, leave=True) as pbar:
                def tqdm_callback(count: int, message: str):
                    pbar.update(count - pbar.n)

                manager.progress_callback = tqdm_callback
                stats = manager.process_file(
                    str(file_path),
                    source_type=source_type,
                    skip_roles=skip_roles,
                    dry_run=dry_run
                )
                pbar.total = stats.events_processed
                pbar.refresh()
        else:
            stats = manager.process_file(
                str(file_path),
                source_type=source_type,
                skip_roles=skip_roles,
                dry_run=dry_run
            )

        # Show results
        click.echo(f"\n✅ Ingestion Complete!", err=True)
        click.echo(f"   Duration: {stats.duration_seconds:.1f}s", err=True)
        click.echo(f"   Events processed: {stats.events_processed}", err=True)
        click.echo(f"   Events stored: {stats.events_stored}", err=True)
        click.echo(f"   Events skipped: {stats.events_skipped}", err=True)
        click.echo(f"   Conversations: {stats.conversations_count}", err=True)
        click.echo(f"   PII redactions: {stats.pii_redactions}", err=True)

        if stats.errors > 0:
            click.echo(f"   ⚠️  Errors: {stats.errors}", err=True)

        if stats.events_per_second > 0:
            click.echo(f"   Speed: {stats.events_per_second:.0f} events/sec", err=True)

        if dry_run:
            click.echo(f"\n   (Dry run - no data was stored)", err=True)
        else:
            click.echo(f"\n   Use 'vidurai recall --project {project}' to search imported memories.", err=True)

    except Exception as e:
        click.echo(f"\n❌ Error: {e}", err=True)
        import traceback
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)


# ============================================================================
# Sprint 3: The Interaction Layer - Chat REPL
# ============================================================================

@cli.command()
@click.option('--project', default='.', help='Project context path')
def chat(project):
    """Start the interactive Vidurai Voice session (REPL).

    Launch an interactive shell for:
    - Viewing files with syntax highlighting
    - Searching project memories
    - Getting AI-ready context

    The REPL uses a Hybrid Intent Router to understand your queries:
    - File names -> Show file contents
    - Code verbs (show, cat, read) -> Code retrieval
    - Other text -> Memory search

    Examples:
        vidurai chat                      # Start in current directory
        vidurai chat --project /my/proj   # Start with specific project
    """
    # [CTO Mandate] Canonicalize path to prevent split-brain projects
    project = os.path.abspath(project)
    
    # Lazy import and availability check
    try:
        import prompt_toolkit
        from vidurai.repl import ViduraiREPL
        REPL_AVAILABLE = True
    except ImportError:
        REPL_AVAILABLE = False
    
    if not REPL_AVAILABLE:
        click.echo("❌ Interactive REPL not available.", err=True)
        click.echo("   Install dependencies: pip install prompt_toolkit pygments", err=True)
        sys.exit(1)

    try:
        from vidurai.repl import start_repl
        start_repl(project)
    except ImportError as e:
        click.echo(f"❌ Missing dependency: {e}", err=True)
        click.echo("   Install: pip install prompt_toolkit pygments", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"❌ Error starting REPL: {e}", err=True)
        sys.exit(1)


# ============================================================================
# Sprint 4: The Shadow Layer - Safe Code Modification
# ============================================================================

@cli.command()
@click.argument('file_path', type=click.Path(exists=True))
@click.option('--dry-run', is_flag=True, help='Show diff only, do not apply changes')
@click.option('--simulate', is_flag=True, help='(Test Mode) Appends a dummy comment to verify isolation')
@click.option('--show-info', is_flag=True, help='Show shadow workspace information')
def fix(file_path, dry_run, simulate, show_info):
    """Agentic Fixer (Shadow Mode). Safely modifies code in isolation.

    Uses a ShadowWorkspace to stage changes in a temporary directory,
    allowing you to preview diffs before applying to the real file.

    Zero Trust Architecture:
    - Original files are NEVER modified directly
    - All changes staged in shadow workspace
    - User must explicitly confirm before promotion

    Examples:
        vidurai fix src/main.py --simulate         # Test with dummy change
        vidurai fix src/main.py --simulate --dry-run  # Preview only
        vidurai fix src/main.py --show-info        # Show workspace info
    """
    from vidurai.core.shadow import ShadowWorkspace

    workspace = ShadowWorkspace('.')

    try:
        # Show workspace info
        if show_info:
            info = workspace.get_session_info()
            click.echo(f"\n🛡️ Shadow Workspace Info:")
            click.echo(f"   Session ID: {info['session_id']}")
            click.echo(f"   Project: {info['project_path']}")
            click.echo(f"   Shadow Root: {info['shadow_root']}")
            click.echo(f"   Created: {info['created_at'][:19]}")
            click.echo()

        # Stage the file
        shadow_path = workspace.stage_file(file_path)
        click.echo(f"\n🛡️ Shadow Workspace Active")
        click.echo(f"   Original: {file_path}")
        click.echo(f"   Shadow:   {shadow_path}")

        # Apply change (simulation or future real logic)
        if simulate:
            click.echo(f"\n🔧 Simulation Mode: Appending test comment...")
            with open(shadow_path, 'a') as f:
                f.write("\n# Fixed by Vidurai (Shadow Mode) - Test Comment\n")

            # Mark as modified in workspace
            workspace._staged_files[str(workspace._normalize_path(file_path))].modified = True

        # Get and display diff
        diff = workspace.get_diff(file_path)

        if not diff:
            click.echo("\n✨ No changes detected.")
            return

        # Show diff with stats
        stats = workspace.get_diff_stats(file_path)
        click.echo(f"\n📝 Proposed Changes:")
        click.echo(f"   +{stats['additions']} additions, -{stats['deletions']} deletions")
        click.echo()
        click.echo("─" * 60)

        # Colorize diff output
        for line in diff.splitlines():
            if line.startswith('+++') or line.startswith('---'):
                click.echo(click.style(line, bold=True))
            elif line.startswith('+'):
                click.echo(click.style(line, fg='green'))
            elif line.startswith('-'):
                click.echo(click.style(line, fg='red'))
            elif line.startswith('@@'):
                click.echo(click.style(line, fg='cyan'))
            else:
                click.echo(line)

        click.echo("─" * 60)

        # Apply or not
        if dry_run:
            click.echo(f"\n🔒 Dry-run mode: Real file untouched.")
            click.echo(f"   Remove --dry-run to apply changes.")
        else:
            click.echo()
            if click.confirm("⚠️  Promote changes to Production?"):
                workspace.promote_file(file_path)
                click.echo(f"\n✅ Fix applied to: {file_path}")
            else:
                click.echo(f"\n❌ Changes discarded. Original file untouched.")

    except FileNotFoundError as e:
        click.echo(f"\n❌ File not found: {e}", err=True)
        sys.exit(1)
    except Exception as e:
        click.echo(f"\n❌ Error: {e}", err=True)
        import traceback
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
    finally:
        # ALWAYS cleanup - even on errors
        workspace.cleanup()
        click.echo(f"\n🧹 Shadow workspace cleaned up.")


@cli.command()
@click.option('--project', default='.', help='Project path (default: current directory)')
@click.confirmation_option(prompt='⚠️  Delete all memories for this project?')
def clear(project):
    """Clear all memories for a project (irreversible!)"""
    # [CTO Mandate] Canonicalize path to prevent split-brain projects
    project = os.path.abspath(project)
    try:
        db = MemoryDatabase()
        project_id = db.get_or_create_project(project)

        deleted = db.delete_project_memories(project_id)

        click.echo(f"✅ Deleted {deleted} memories from {Path(project).resolve().name}")

    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)


@cli.command()
def info():
    """Show Vidurai installation information"""
    # Lazy import
    from vidurai.storage.database import MemoryDatabase

    try:
        db = MemoryDatabase()

        click.echo("\n" + "=" * 60)
        click.echo("🧠 Vidurai - Persistent AI Memory Layer")
        click.echo("=" * 60)
        click.echo(f"Version: {__version__}")
        click.echo(f"Database: {db.db_path}")

        # Count total memories (using get_connection_for_reading for thread-safe reads)
        conn = db.get_connection_for_reading()
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM memories")
        total = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM projects")
        projects = cursor.fetchone()[0]
        conn.close()

        click.echo(f"Total memories: {total}")
        click.echo(f"Total projects: {projects}")
        click.echo("=" * 60)
        click.echo("\nCommands:")
        click.echo("  vidurai stats            Show memory statistics")
        click.echo("  vidurai recall           Search memories")
        click.echo("  vidurai context          Get AI-ready context")
        click.echo("  vidurai recent           Show recent activity")
        click.echo("  vidurai server           Start MCP server")
        click.echo("  vidurai export           Export memories")
        click.echo("  vidurai clear            Clear project memories")
        click.echo("\nविस्मृति भी विद्या है — 'Forgetting too is knowledge'")
        click.echo("जय विदुराई! 🕉️\n")

        db.close()

    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)


@cli.command()
@click.option('--project', default='.', help='Project path (default: current directory)')
@click.option('--max-hints', default=5, help='Maximum number of hints to display')
@click.option('--min-confidence', default=0.5, help='Minimum confidence threshold (0.0-1.0)')
@click.option('--hint-type', type=click.Choice(['similar_episode', 'pattern_warning', 'success_pattern', 'file_context']),
              multiple=True, help='Specific hint types to show')
@click.option('--show-context', is_flag=True, help='Show detailed context data')
def hints(project, max_hints, min_confidence, hint_type, show_context):
    """Show proactive hints based on your development history (Phase 6.6)"""
    # [CTO Mandate] Canonicalize path to prevent split-brain projects
    project = os.path.abspath(project)
    
    # Lazy import and availability check
    try:
        from vidurai.core.proactive_hints import HintGenerator, ProactiveHintEngine
        from vidurai.core.episode_builder import EpisodeBuilder
        HINTS_AVAILABLE = True
    except ImportError:
        HINTS_AVAILABLE = False
    
    if not HINTS_AVAILABLE:
        click.echo("❌ Proactive hints not available. Install required dependencies.", err=True)
        sys.exit(1)

    try:
        # Initialize components
        builder = EpisodeBuilder()
        hint_engine = ProactiveHintEngine(builder, min_similarity=min_confidence)

        # Get recent episodes for the project
        episodes = builder.get_closed_episodes(limit=50)
        
        if not episodes:
            click.echo("\n💡 No hints available yet.")
            click.echo("   Hints are generated from your development history.")
            click.echo("   Keep working and check back later!\n")
            return

        # Generate hints from the most recent episode
        recent_episode = episodes[0] if episodes else None
        if not recent_episode:
            click.echo("\n💡 No recent development episodes found.")
            return

        # Get hints
        hint_types_list = list(hint_type) if hint_type else None
        hints_list = hint_engine.generate_hints_for_episode(
            recent_episode,
            hint_types=hint_types_list
        )

        # Filter by confidence and limit
        filtered_hints = [h for h in hints_list if h.confidence >= min_confidence]
        filtered_hints = filtered_hints[:max_hints]

        if not filtered_hints:
            click.echo("\n💡 No hints meet the confidence threshold.")
            click.echo(f"   Try lowering --min-confidence (current: {min_confidence})")
            return

        # Display hints
        click.echo(f"\n💡 Found {len(filtered_hints)} hints for {Path(project).name}\n")
        
        for i, hint in enumerate(filtered_hints, 1):
            click.echo(f"{i}. [{hint.hint_type.upper()}] {hint.title}")
            click.echo(f"   Confidence: {hint.confidence:.2f}")
            click.echo(f"   {hint.description}")
            
            if show_context and hint.context:
                click.echo(f"   Context: {hint.context}")
            
            click.echo()

        # Show statistics
        stats = hint_engine.get_statistics()
        click.echo(f"📊 Statistics:")
        click.echo(f"  • Total episodes analyzed: {stats['total_episodes']}")
        click.echo(f"  • Recurring patterns detected: {stats['recurring_patterns']}")
        click.echo(f"  • Co-modification patterns: {stats['comodification_patterns']}")
        click.echo()

    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)
        import traceback
        traceback.print_exc()
        sys.exit(1)


def _get_salience_icon(salience: str) -> str:
    """Get icon for salience level"""
    icons = {
        'CRITICAL': '🔥',
        'HIGH': '⚡',
        'MEDIUM': '📝',
        'LOW': '💬',
        'NOISE': '🔇'
    }
    return icons.get(salience, '📌')


def _format_time_ago(dt: datetime) -> str:
    """Format datetime as human-readable time ago"""
    now = datetime.now()
    diff = now - dt

    if diff.days > 0:
        return f"{diff.days}d ago"
    elif diff.seconds >= 3600:
        hours = diff.seconds // 3600
        return f"{hours}h ago"
    elif diff.seconds >= 60:
        mins = diff.seconds // 60
        return f"{mins}m ago"
    else:
        return "just now"


# ============================================================================
# SF-V2 Commands: Memory Pinning & Forgetting Ledger
# ============================================================================

@cli.command()
@click.argument('memory_id', type=int)
@click.option('--project', default='.', help='Project path (default: current directory)')
@click.option('--reason', help='Reason for pinning this memory')
def pin(memory_id, project, reason):
    """Pin a memory to prevent it from being forgotten (SF-V2)"""
    # [CTO Mandate] Canonicalize path to prevent split-brain projects
    project = os.path.abspath(project)
    
    SF_V2_AVAILABLE = _check_sf_v2_available()
    if not SF_V2_AVAILABLE:
        click.echo("❌ SF-V2 components not available. Install latest version.", err=True)
        return

    try:
        # Lazy imports
        from vidurai.storage.database import MemoryDatabase
        from vidurai.core.memory_pin_manager import MemoryPinManager
        
        db = MemoryDatabase()
        pin_manager = MemoryPinManager(db)

        success = pin_manager.pin(memory_id, reason=reason, pinned_by='user')

        if success:
            click.echo(f"📌 Pinned memory {memory_id}")
            if reason:
                click.echo(f"   Reason: {reason}")
            click.echo(f"   This memory will NEVER be forgotten.")
        else:
            click.echo(f"❌ Failed to pin memory {memory_id}", err=True)
            click.echo(f"   Check: memory exists, not at pin limit (50/project)", err=True)

    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)


@cli.command()
@click.argument('memory_id', type=int)
@click.option('--project', default='.', help='Project path (default: current directory)')
def unpin(memory_id, project):
    """Unpin a memory to allow forgetting (SF-V2)"""
    # [CTO Mandate] Canonicalize path to prevent split-brain projects
    project = os.path.abspath(project)
    
    SF_V2_AVAILABLE = _check_sf_v2_available()
    if not SF_V2_AVAILABLE:
        click.echo("❌ SF-V2 components not available.", err=True)
        return

    try:
        # Lazy imports
        from vidurai.storage.database import MemoryDatabase
        from vidurai.core.memory_pin_manager import MemoryPinManager
        
        db = MemoryDatabase()
        pin_manager = MemoryPinManager(db)

        success = pin_manager.unpin(memory_id)

        if success:
            click.echo(f"📍 Unpinned memory {memory_id}")
            click.echo(f"   This memory can now be forgotten by retention policies.")
        else:
            click.echo(f"❌ Failed to unpin memory {memory_id}", err=True)

    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)


@cli.command()
@click.option('--project', default='.', help='Project path (default: current directory)')
@click.option('--show-content', is_flag=True, help='Show memory content (not just IDs)')
def pins(project, show_content):
    """List all pinned memories (SF-V2)"""
    # [CTO Mandate] Canonicalize path to prevent split-brain projects
    project = os.path.abspath(project)
    
    SF_V2_AVAILABLE = _check_sf_v2_available()
    if not SF_V2_AVAILABLE:
        click.echo("❌ SF-V2 components not available.", err=True)
        return

    try:
        # Lazy imports
        from vidurai.storage.database import MemoryDatabase
        from vidurai.core.memory_pin_manager import MemoryPinManager
        
        db = MemoryDatabase()
        pin_manager = MemoryPinManager(db)

        pinned_memories = pin_manager.get_pinned_memories(project)

        if not pinned_memories:
            click.echo("📌 No pinned memories for this project.")
            return

        click.echo(f"📌 Pinned Memories ({len(pinned_memories)}):\n")

        for mem in pinned_memories:
            click.echo(f"  ID: {mem['id']}")
            click.echo(f"     Salience: {mem['salience']}")
            click.echo(f"     Created: {mem['created_at'][:19]}")

            if show_content:
                click.echo(f"     Gist: {mem['gist'][:100]}...")

            click.echo()

        # Show statistics
        stats = pin_manager.get_statistics()
        total_pins = stats.get('total_pins', 0)
        max_pins = stats.get('max_pins_per_project', 50)

        click.echo(f"Total Pins Across All Projects: {total_pins}")
        click.echo(f"Max Pins Per Project: {max_pins}")

    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)


@cli.command(name="forgetting-log")
@click.option('--limit', default=10, help='Number of events to show (default: 10)')
@click.option('--project', help='Filter by project path')
@click.option('--event-type', type=click.Choice(['consolidation', 'decay', 'aggregation', 'archive', 'restore', 'purge']),
              help='Filter by event type')
def forgetting_log(limit, project, event_type):
    """Show forgetting event log for transparency (SF-V2)"""
    # [CTO Mandate] Canonicalize path to prevent split-brain projects
    if project:
        project = os.path.abspath(project)
    
    SF_V2_AVAILABLE = _check_sf_v2_available()
    if not SF_V2_AVAILABLE:
        click.echo("❌ SF-V2 components not available.", err=True)
        return

    try:
        # Lazy import
        from vidurai.core.forgetting_ledger import get_ledger
        
        ledger = get_ledger()
        events = ledger.get_events(project=project, event_type=event_type, limit=limit)

        if not events:
            click.echo("📋 No forgetting events recorded.")
            return

        click.echo(f"📋 Forgetting Log (last {len(events)} events):\n")

        for event in events:
            timestamp = event.timestamp.strftime('%Y-%m-%d %H:%M:%S')
            compression = event.get_compression_ratio()

            click.echo(f"[{timestamp}] {event.event_type.upper()}")
            click.echo(f"  Action: {event.action}")
            click.echo(f"  Reason: {event.reason}")
            click.echo(f"  Impact: {event.memories_before} → {event.memories_after} memories ({compression:.0%} reduction)")

            if event.entities_preserved > 0:
                click.echo(f"  Preserved: {event.entities_preserved} entities, "
                          f"{event.root_causes_preserved} root causes, "
                          f"{event.resolutions_preserved} resolutions")

            click.echo(f"  Policy: {event.policy}")
            click.echo(f"  Reversible: {'Yes' if event.reversible else 'No'}")
            click.echo()

    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)


@cli.command(name="forgetting-stats")
@click.option('--project', help='Filter by project path')
@click.option('--days', default=30, help='Look back N days (default: 30)')
def forgetting_stats(project, days):
    """Show forgetting statistics (SF-V2)"""
    # Lazy import SF-V2 components
    try:
        from vidurai.core.forgetting_ledger import get_ledger
    except ImportError:
        click.echo("❌ SF-V2 components not available.", err=True)
        return

    # [CTO Mandate] Canonicalize path to prevent split-brain projects
    if project:
        project = os.path.abspath(project)

    try:
        from datetime import timedelta

        ledger = get_ledger()
        since = datetime.now() - timedelta(days=days)
        stats = ledger.get_statistics(project=project, since=since)

        if stats['total_events'] == 0:
            click.echo(f"📊 No forgetting events in last {days} days.")
            return

        click.echo(f"📊 Forgetting Statistics (last {days} days):\n")
        click.echo(f"Total Events: {stats['total_events']}")
        click.echo(f"Events by Type:")

        for event_type, count in stats['by_type'].items():
            click.echo(f"  {event_type}: {count}")

        click.echo(f"\nMemories Removed: {stats['total_memories_removed']}")
        click.echo(f"Entities Preserved: {stats['total_entities_preserved']}")
        click.echo(f"Root Causes Preserved: {stats['total_root_causes_preserved']}")
        click.echo(f"Resolutions Preserved: {stats['total_resolutions_preserved']}")
        click.echo(f"Average Compression: {stats['average_compression_ratio']:.0%}")

        if stats['time_span']['oldest'] and stats['time_span']['newest']:
            click.echo(f"\nTime Span:")
            click.echo(f"  Oldest Event: {stats['time_span']['oldest'][:19]}")
            click.echo(f"  Newest Event: {stats['time_span']['newest'][:19]}")

    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)


@cli.command()
@click.option('--path', 'project_path', default='.', help='Project path (default: current directory)')
@click.option('--project', default=None, help='Alias for --path (backward compatibility)')
@click.option('--apply', 'apply_changes', is_flag=True, default=False, help='Execute consolidation and reversible archival (default is dry-run)')
@click.option('--archive-age-days', type=int, default=30, help='Age threshold in days for low-salience archival')
@click.option('--json', 'as_json', is_flag=True, default=False, help='Output machine-readable JSON')
@click.option('--force', is_flag=True, default=False, help='Legacy alias for --apply')
def hygiene(project_path, project, apply_changes, archive_age_days, as_json, force):
    """
    Vismriti 3.0 memory hygiene — preview (default) or apply policy-driven
    consolidation and reversible cold archival.
    """
    target_path = os.path.abspath(project or project_path)
    do_apply = bool(apply_changes or force)

    try:
        from vidurai.core.vismriti_lifecycle import VismritiLifecycleEngine, VismritiPolicy
        from vidurai.storage.database import MemoryDatabase

        policy = VismritiPolicy(archive_age_days=archive_age_days)
        db = MemoryDatabase()
        try:
            plan = VismritiLifecycleEngine(db).evaluate_project(
                target_path,
                policy=policy,
                dry_run=not do_apply,
            )
        finally:
            db.close()

        if as_json:
            click.echo(json.dumps(plan.to_dict(), indent=2, ensure_ascii=False))
            return

        mode_label = "APPLIED" if do_apply else "DRY-RUN PREVIEW"
        click.echo(f"Vismriti 3.0 Hygiene ({mode_label}) — {target_path}")
        click.echo(f"  Active memories:       {plan.active_before} -> {plan.active_after}")
        click.echo(f"  Protected (immune):    {len(plan.protected_ids)}")
        click.echo(f"  Duplicate clusters:    {len(plan.duplicate_clusters)}")
        click.echo(f"  Archive candidates:    {len(plan.archive_candidate_ids)}")
        click.echo(f"  Contradictions found:  {len(plan.contradictions_detected)}")
        if plan.archive_ids_created:
            click.echo(f"  Archives created:      {', '.join(plan.archive_ids_created)}")
        if not do_apply and (plan.duplicate_clusters or plan.archive_candidate_ids):
            click.echo("  Run 'vidurai hygiene --path <dir> --apply' to execute safely (reversible).")
    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)
        sys.exit(1)


@cli.command(name="restore")
@click.argument("archive_id")
@click.option('--path', 'project_path', default=None, help='Optional project path scope check')
def restore_archive_cmd(archive_id, project_path):
    """Restore a reversible Vismriti 3.0 cold archive bundle by archive_id."""
    from vidurai.core.archival.portable_archive import PortableArchiver
    from vidurai.storage.database import MemoryDatabase

    db = MemoryDatabase()
    try:
        puuid = None
        if project_path:
            abs_p = os.path.abspath(project_path)
            with db.get_connection_for_reading() as conn:
                row = conn.execute("SELECT project_uuid FROM projects WHERE path = ? LIMIT 1", (abs_p,)).fetchone()
                if row and row[0]:
                    puuid = str(row[0])
        res = PortableArchiver().restore_archive(db, archive_id, project_uuid=puuid)
    except Exception as e:
        click.echo(f"❌ Restore failed: {e}", err=True)
        sys.exit(1)
    finally:
        db.close()

    click.echo(
        f"Restored {res.restored_count} record(s) from {res.archive_id} "
        f"(skipped {res.skipped_existing_count} already active)."
    )


@cli.command()
@click.argument('code', required=False)
@click.option('--file', '-f', help='File to audit')
def audit(code, file):
    """
    Audit code for security risks.

    Checks Python code for dangerous patterns:
    - Banned imports (os, subprocess, shutil, sys)
    - Dangerous calls (os.system, eval, exec)

    Examples:
        vidurai audit "import os; os.system('ls')"
        vidurai audit -f /path/to/script.py
    """
    try:
        from vidurai.core.verification.auditor import CodeAuditor

        auditor = CodeAuditor()

        if file:
            # Audit file
            warnings, language = auditor.scan_file(file)
            click.echo(f"🔍 Auditing: {file} (detected: {language})\n")
        elif code:
            # Audit code string
            warnings = auditor.scan_safety(code)
            click.echo(f"🔍 Auditing code snippet...\n")
        else:
            click.echo("❌ Please provide code or --file option.", err=True)
            return

        if warnings:
            click.echo(f"⚠️  Found {len(warnings)} security warning(s):\n")
            for i, warning in enumerate(warnings, 1):
                click.echo(f"  {i}. {warning}")
            click.echo()
            click.echo("🛑 Code flagged for manual review.")
        else:
            click.echo("✅ No security issues found.")

    except ImportError:
        click.echo("❌ Verification module not available.", err=True)
    except Exception as e:
        click.echo(f"❌ Error: {e}", err=True)



@cli.command("mcp-gateway")
@click.option("--client-id", required=True, help="Authenticated Client ID")
def mcp_gateway(client_id):
    """Start the standards-compliant MCP Stdio Gateway"""
    import logging
    import os
    # Disable global logging to avoid corrupting stdio transport
    logging.getLogger().setLevel(logging.CRITICAL)
    
    token = os.environ.get("MCP_CLIENT_TOKEN")
    if not token:
        import sys
        sys.stderr.write("Error: MCP_CLIENT_TOKEN environment variable is required\\n")
        sys.exit(1)
        
    from vidurai.daemon.mcp.gateway import MCPGateway
    import anyio
    
    from vidurai.storage.database import MemoryDatabase
    from vidurai.core.preflight import assert_core_preflight, PreflightError
    try:
        db = MemoryDatabase()
        assert_core_preflight(db)
    except PreflightError as e:
        import sys
        sys.stderr.write(f"Preflight Error: {e}\n")
        sys.exit(1)
    except Exception as e:
        import sys
        sys.stderr.write(f"Preflight Error: {e}\n")
        sys.exit(1)
    gateway = MCPGateway(client_id=client_id, token=token)
    try:
        anyio.run(gateway.run)
    except KeyboardInterrupt:
        pass

@cli.command("mcp-grant")
@click.argument("client_id")
@click.argument("permission", type=click.Choice(["read-only", "sensitive-read", "memory-mutation", "evidence-mutation", "admin"]))
def mcp_grant(client_id, permission):
    """Grant an MCP permission to a client"""
    from vidurai.daemon.mcp.permissions import PermissionManager, Permission, ClientAuthenticator
    pm = PermissionManager()
    auth = ClientAuthenticator()
    
    # Ensure client has a credential
    token = auth._creds.get(client_id)
    if not token:
        token = auth.generate_credential(client_id)
        click.echo(f"Generated new credential for {client_id}: {token}")
        
    pm.grant(client_id, Permission(permission))
    click.echo(f"Granted {permission} to {client_id}")

@cli.command("mcp-revoke")
@click.argument("client_id")
@click.argument("permission", required=False, type=click.Choice(["read-only", "sensitive-read", "memory-mutation", "evidence-mutation", "admin"]))
def mcp_revoke(client_id, permission):
    """Revoke an MCP permission from a client"""
    from vidurai.daemon.mcp.permissions import PermissionManager, Permission, ClientAuthenticator
    pm = PermissionManager()
    auth = ClientAuthenticator()
    if permission:
        pm.revoke(client_id, Permission(permission))
        click.echo(f"Revoked {permission} from {client_id}")
    else:
        pm.revoke(client_id)
        auth.revoke(client_id)
        click.echo(f"Revoked all permissions and credentials from {client_id}")


@cli.group()
def capsule():
    """WP-07 Context Capsule Management"""
    pass

@capsule.command("list-pending")
def list_pending():
    """List all pending Context Capsule previews."""
    from vidurai.storage.database import MemoryDatabase
    db = MemoryDatabase()
    with db.get_connection_for_reading() as conn:
        rows = conn.execute("SELECT capsule_id, client_id, task, created_at FROM context_capsules WHERE status = 'preview'").fetchall()
    
    if not rows:
        click.echo("No pending capsules.")
        return
        
    for r in rows:
        click.echo(f"ID: {r['capsule_id']} | Client: {r['client_id']} | Task: {r['task']} | Created: {r['created_at']}")

@capsule.command("approve")
@click.argument("capsule_id")
@click.argument("client_id")
def approve_capsule_cmd(capsule_id, client_id):
    """Approve a context capsule preview"""
    from vidurai.daemon.capsules.service import CapsuleService
    from vidurai.storage.database import MemoryDatabase
    db = MemoryDatabase()
    service = CapsuleService(db)
    
    capsule = service.get_capsule(capsule_id)
    if not capsule:
        click.echo("Failed to approve. Capsule not found.")
        return
        
    with db.get_connection_for_reading() as conn:
        row = conn.execute("SELECT path FROM projects WHERE project_uuid = ?", (capsule.project_uuid,)).fetchone()
    project_path = row['path'] if row else ""
        
    if service.approve_capsule(client_id, capsule_id, project_path=project_path):
        click.echo("Approved.")
    else:
        click.echo("Failed to approve.")

@capsule.command("reject")
@click.argument("capsule_id")
@click.argument("client_id")
def reject_capsule_cmd(capsule_id, client_id):
    """Reject a context capsule preview"""
    from vidurai.daemon.capsules.service import CapsuleService
    from vidurai.storage.database import MemoryDatabase
    db = MemoryDatabase()
    service = CapsuleService(db)
    if service.reject_capsule(client_id, capsule_id):
        click.echo("Rejected.")
    else:
        click.echo("Failed to reject.")

cli.add_command(capsule)


@cli.group("agent-context")
def agent_context_group():
    """AI-00.5 Agent Context Capsule management and export."""
    pass


@agent_context_group.command("export")
@click.option("--project", required=True, help="Project path or scope identifier")
@click.option("--role", required=True, help="Agent role (implementation_executor, research_narrative, senior_engineering_reviewer)")
@click.option("--task", default=None, help="Task objective description")
@click.option("--task-id", default=None, help="Task ID")
@click.option("--known-baseline", default=None, help="Known baseline hash for delta mode")
@click.option("--format", "output_format", type=click.Choice(["markdown", "json"]), default="markdown", help="Output format")
@click.option("--output", type=click.Path(), help="Output file (default: stdout)")
def agent_context_export(project, role, task, task_id, known_baseline, output_format, output):
    """Export an Agent Context Capsule for use in ChatGPT or other agents."""
    from vidurai.storage.database import MemoryDatabase
    from vidurai.daemon.capsules.contract_service import ContractService

    db = MemoryDatabase()
    service = ContractService(db)

    task_dict = None
    if task:
        task_dict = {"task_id": task_id or "manual", "task_title": task, "objective": task}

    capsule = service.compose_agent_context(
        project_scope=project,
        agent_role=role,
        task=task_dict,
        known_baseline_hash=known_baseline,
    )

    if output_format == "markdown":
        result = capsule.to_markdown()
    else:
        result = json.dumps(capsule.to_dict(), indent=2)

    if output:
        with open(output, "w") as f:
            f.write(result)
        click.echo(f"✅ Agent context capsule written to {output}")
        click.echo(f"   Baseline: {capsule.baseline_hash[:12]}")
        click.echo(f"   Context hash: {capsule.context_hash[:12]}")
        click.echo(f"   Size: {capsule.total_bytes} bytes, {capsule.total_items} items")
    else:
        click.echo(result)


@agent_context_group.command("contract")
@click.argument("action", type=click.Choice(["create", "inspect", "activate", "supersede", "archive", "compare", "list"]))
@click.option("--contract-id", default=None, help="Contract ID for inspect/activate/supersede/archive")
@click.option("--type", "contract_type", type=click.Choice(["human", "project", "agent_capability"]), help="Contract type for create")
@click.option("--name", default=None, help="Contract name for create")
@click.option("--scope", default=None, help="Contract scope (global, project path, or role name)")
@click.option("--content-file", type=click.Path(exists=True), help="JSON file with contract content for create/supersede")
@click.option("--reason", default="Manual update", help="Change reason")
@click.option("--v1", type=int, default=None, help="First version for compare")
@click.option("--v2", type=int, default=None, help="Second version for compare")
def agent_context_contract(action, contract_id, contract_type, name, scope, content_file, reason, v1, v2):
    """Manage operating contracts (create, inspect, activate, supersede, archive, compare, list)."""
    from vidurai.storage.database import MemoryDatabase
    from vidurai.daemon.capsules.contract_service import ContractService
    from vidurai.daemon.capsules.contracts import ContractType as CT, ContractStatus

    db = MemoryDatabase()
    service = ContractService(db)

    if action == "list":
        with db.get_connection_for_reading() as conn:
            rows = conn.execute("SELECT * FROM operating_contracts ORDER BY contract_type, scope, status").fetchall()
        if not rows:
            click.echo("No contracts found.")
            return
        for row in rows:
            click.echo(f"  [{row['status']}] {row['contract_type']}/{row['scope']} — {row['name']} (v{row['current_version']}) id={row['contract_id'][:12]}")

    elif action == "create":
        if not contract_type or not name or not scope or not content_file:
            click.echo("Error: --type, --name, --scope, and --content-file are required for create.")
            return
        with open(content_file) as f:
            content = json.load(f)
        contract = service.create_contract(
            contract_type=CT(contract_type), name=name, scope=scope,
            content=content, changed_by="cli", change_reason=reason,
        )
        click.echo(f"✅ Created contract: {contract.contract_id[:12]} ({contract.name})")

    elif action == "inspect":
        if not contract_id:
            click.echo("Error: --contract-id is required for inspect.")
            return
        contract = service.get_contract(contract_id)
        if not contract:
            click.echo(f"Contract {contract_id} not found.")
            return
        ver = service.get_contract_version(contract_id)
        click.echo(json.dumps({**contract.to_dict(), "content": ver.content if ver else {}}, indent=2))

    elif action == "activate":
        if not contract_id:
            click.echo("Error: --contract-id is required for activate.")
            return
        ok = service.activate_contract(contract_id)
        click.echo(f"{'✅ Activated' if ok else '❌ Cannot activate'}: {contract_id[:12]}")

    elif action == "supersede":
        if not contract_id or not content_file:
            click.echo("Error: --contract-id and --content-file are required for supersede.")
            return
        with open(content_file) as f:
            content = json.load(f)
        ver = service.supersede_contract(contract_id, content, changed_by="cli", change_reason=reason)
        if ver:
            click.echo(f"✅ Superseded to version {ver.version}")
        else:
            click.echo("❌ Cannot supersede contract.")

    elif action == "archive":
        if not contract_id:
            click.echo("Error: --contract-id is required for archive.")
            return
        ok = service.archive_contract(contract_id)
        click.echo(f"{'✅ Archived' if ok else '❌ Cannot archive'}: {contract_id[:12]}")

    elif action == "compare":
        if not contract_id or v1 is None or v2 is None:
            click.echo("Error: --contract-id, --v1, and --v2 are required for compare.")
            return
        diff = service.compare_versions(contract_id, v1, v2)
        click.echo(json.dumps(diff, indent=2))


cli.add_command(agent_context_group)


@cli.group("state")
def state_group():
    """CTX-01 governed Current Accepted State administration."""


@state_group.command("promote")
@click.option("--project", required=True)
@click.option("--content-file", type=click.Path(exists=True), required=True)
@click.option("--provenance", required=True)
@click.option("--confirmed-by", required=True)
def state_promote(project, content_file, provenance, confirmed_by):
    """Explicitly promote founder/architect-confirmed operational state."""
    from vidurai.storage.database import MemoryDatabase
    from vidurai.daemon.orchestration import OrchestrationService
    with open(content_file) as f:
        content = json.load(f)
    state = OrchestrationService(MemoryDatabase()).promote_state(project, content, provenance, confirmed_by)
    click.echo(json.dumps({k: state[k] for k in ("state_id", "project_scope", "state_version", "content_hash", "confirmed_by")}, indent=2))


@state_group.command("show")
@click.option("--project", required=True)
def state_show(project):
    from vidurai.storage.database import MemoryDatabase
    from vidurai.daemon.orchestration import OrchestrationService
    state = OrchestrationService(MemoryDatabase()).get_current_state(project)
    click.echo(json.dumps(state or {"status": "no_governed_state"}, indent=2))


@state_group.command("alias")
@click.option("--project", required=True)
@click.option("--alias", required=True)
@click.option("--provenance", required=True)
def state_alias(project, alias, provenance):
    from vidurai.storage.database import MemoryDatabase
    from vidurai.daemon.orchestration import OrchestrationService
    OrchestrationService(MemoryDatabase()).register_alias(project, alias, provenance)
    click.echo("Alias registered.")


@cli.group("task")
def task_group():
    """Task intake plus explicit governed task administration."""


@task_group.command("intake")
@click.argument("project")
@click.argument("goal")
@click.option("--mode", type=click.Choice(["auto", "lean", "guarded", "strict"], case_sensitive=False), default="auto", show_default=True)
@click.option("--start", is_flag=True, help="Create and approve this as the current governed task after confirmation.")
@click.option("--yes", "assume_yes", is_flag=True, help="Confirm --start non-interactively; intended for explicit automation and tests.")
@click.option("--json", "as_json", is_flag=True, help="Show detailed intake data as JSON.")
def task_intake(project, goal, mode, start, assume_yes, as_json):
    """Recommend the minimum sufficient execution path; use --start for explicit activation."""
    from vidurai.storage.database import MemoryDatabase
    from vidurai.core.maintainer import MaintainerService

    service = MaintainerService(MemoryDatabase())
    intake = service.task_intake(project, goal, mode.lower())
    if start:
        if intake['human_decision_required_now']:
            raise click.ClickException('This goal needs a founder direction decision before it can be started.')
        if not assume_yes and not click.confirm("Start this as the project's current task?", default=True):
            click.echo('Task preview only; no task was started.')
            return
        started = service.start_task(project, goal, mode.lower())
        if as_json:
            click.echo(json.dumps(started, indent=2, ensure_ascii=False))
        else:
            click.echo('Task started as current governed work. No AI agent was launched.')
        return
    if as_json:
        click.echo(json.dumps(intake, indent=2, ensure_ascii=False))
        return
    click.echo(f"Task: {intake['understood_goal']}")
    click.echo(f"Disposition: {intake['disposition'].replace('_', ' ')}")
    click.echo(f"Execution mode: {intake['recommended_execution_mode']} — {intake['why']}")
    click.echo("Capabilities: " + ", ".join(intake['capabilities']))
    click.echo(f"Research required: {'Yes' if intake['research_required'] else 'No'}")
    click.echo(f"Independent review required: {'Yes' if intake['independent_review_required'] else 'No'}")
    click.echo(f"Human decision required now: {'Yes' if intake['human_decision_required_now'] else 'No'}")
    if intake['drag_signals']:
        for signal in intake['drag_signals']:
            click.echo(f"DRAG: {signal['code']} — {signal['message']}")
            click.echo(f"  Action: {signal['recommendation']}")


@task_group.command("create")
@click.option("--project", required=True)
@click.option("--content-file", type=click.Path(exists=True), required=True)
@click.option("--provenance", required=True)
def task_create(project, content_file, provenance):
    from vidurai.storage.database import MemoryDatabase
    from vidurai.daemon.orchestration import OrchestrationService
    with open(content_file) as f: data = json.load(f)
    result = OrchestrationService(MemoryDatabase()).create_task(project, data["title"], data["objective"], data["requested_role"], data.get("approved_scope", []), data.get("acceptance_criteria", []), data.get("constraints", []), data.get("forbidden_scope", []), provenance)
    click.echo(json.dumps(result, indent=2))


@task_group.command("approve")
@click.option("--task-id", required=True)
@click.option("--approved-by", required=True)
def task_approve(task_id, approved_by):
    from vidurai.storage.database import MemoryDatabase
    from vidurai.daemon.orchestration import OrchestrationService
    click.echo(json.dumps(OrchestrationService(MemoryDatabase()).approve_task(task_id, approved_by), indent=2))


@cli.group("handoff")
def handoff_group():
    """CTX-01 governed handoff capsules."""


@handoff_group.command("export")
@click.argument("handoff_id")
@click.option("--format", "output_format", type=click.Choice(["markdown", "json"]), default="markdown")
@click.option("--output", type=click.Path())
def handoff_export(handoff_id, output_format, output):
    from vidurai.storage.database import MemoryDatabase
    from vidurai.daemon.orchestration import OrchestrationService
    service = OrchestrationService(MemoryDatabase())
    handoff = service.get_handoff(handoff_id)
    if not handoff:
        raise click.ClickException("Handoff not found")
    result = service.export_handoff_markdown(handoff_id) if output_format == "markdown" else json.dumps(handoff, indent=2)
    if output:
        with open(output, "w") as f: f.write(result)
    else:
        click.echo(result)


@handoff_group.command("show")
@click.argument("handoff_id")
def handoff_show(handoff_id):
    from vidurai.storage.database import MemoryDatabase
    from vidurai.daemon.orchestration import OrchestrationService
    click.echo(json.dumps(OrchestrationService(MemoryDatabase()).get_handoff(handoff_id) or {"status": "not_found"}, indent=2))

@handoff_group.command("export-latest")
@click.option("--project", required=True)
@click.option("--audience", required=True)
@click.option("--format", "output_format", type=click.Choice(["markdown", "json"]), default="markdown")
@click.option("--output", type=click.Path())
def handoff_export_latest(project, audience, output_format, output):
    from vidurai.storage.database import MemoryDatabase
    from vidurai.daemon.workflow import WorkLifecycleService
    rendered = WorkLifecycleService(MemoryDatabase()).export_latest(project, audience, output_format)
    if output:
        with open(output, "w") as handle: handle.write(rendered)
    else: click.echo(rendered)

@cli.group("drag")
def drag_group():
    """DRAG-02 advisory task-health reports."""


@drag_group.command("report")
@click.option("--project", required=True)
@click.option("--task", "task_id")
@click.option("--format", "output_format", type=click.Choice(["markdown", "json"]), default="markdown")
@click.option("--output", type=click.Path())
def drag_report(project, task_id, output_format, output):
    """Export bounded, evidence-backed task health without raw logs."""
    from vidurai.storage.database import MemoryDatabase
    from vidurai.daemon.drag_live import LiveDragService
    rendered = LiveDragService(MemoryDatabase()).export_report(project, task_id, output_format)
    if output:
        with open(output, "w") as handle: handle.write(rendered)
    else:
        click.echo(rendered)


@cli.command("diagnose")
def diagnose():
    """Run health diagnostics and system checks."""
    import platform
    import sqlite3
    import psutil
    from pathlib import Path
    
    click.echo("--- Vidurai Diagnostics ---")
    click.echo(f"OS: {platform.system()} {platform.release()} ({platform.architecture()[0]})")
    click.echo(f"Python: {platform.python_version()}")
    click.echo(f"Vidurai Version: {__version__}")
    
    # Check daemon
    is_running = False
    for p in psutil.process_iter(['name', 'cmdline']):
        try:
            if p.info['cmdline'] and 'vidurai' in p.info['cmdline'] and 'daemon' in p.info['cmdline']:
                is_running = True
                break
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass
    click.echo(f"Daemon State: {'RUNNING' if is_running else 'STOPPED'}")
    
    # Check database
    db_path = Path(os.environ.get("VIDURAI_DB_PATH", VIDURAI_HOME / "vidurai.db"))
    if db_path.exists():
        try:
            conn = sqlite3.connect(db_path)
            cursor = conn.execute("SELECT value FROM metadata WHERE key='schema_version'")
            row = cursor.fetchone()
            db_version = row[0] if row else 'unknown'
            click.echo(f"Database: Present (v{db_version})")
            
            # Check pairings (no secrets)
            cursor = conn.execute("SELECT client_id, active FROM mcp_clients")
            clients = cursor.fetchall()
            if clients:
                click.echo(f"Paired Clients: {len(clients)}")
                for cid, active in clients:
                    click.echo(f"  - {cid} (Active: {bool(active)})")
            else:
                click.echo("Paired Clients: 0")
                
            conn.close()
        except Exception as e:
            click.echo(f"Database: Error ({e})")
    else:
        click.echo("Database: Not found")
        
    try:
        from vidurai.core.providers.config import LocalInferenceConfig
        from vidurai.core.providers.lm_studio import LMStudioProvider
        config = LocalInferenceConfig()
        provider = LMStudioProvider(config)
        click.echo(f"AI provider: {config.provider_type}")
        click.echo(f"Provider status: {'available' if provider.health() else 'unavailable'}")
        click.echo(f"Configured model: {config.model_id}")
        click.echo("Inference mode: local")
    except Exception as e:
        click.echo(f"AI provider: error ({e})")

    click.echo("--- End Diagnostics ---")

@cli.group("intelligence")
def intelligence():
    """AI-01 Local Intelligence operations."""
    pass

@intelligence.command("ask")
@click.option("--project", required=True, help="Absolute path to project root")
@click.option("--role", required=True, help="Agent role (e.g. implementation_executor)")
@click.option("--task", required=True, help="Task instruction/question")
def intelligence_ask(project, role, task):
    """Ask a question using the local LM Studio model."""
    from vidurai.storage.database import MemoryDatabase
    from vidurai.daemon.capsules.contract_service import ContractService
    from vidurai.core.providers.config import LocalInferenceConfig
    from vidurai.core.providers.lm_studio import LMStudioProvider
    import json
    
    click.echo("Generating Context Capsule...")
    db_path = Path(os.environ.get("VIDURAI_DB_PATH", VIDURAI_HOME / "vidurai.db"))
    db = MemoryDatabase(db_path=db_path)
    service = ContractService(db)
    
    capsule = service.compose_agent_context(project, role, task={"objective": task, "allowed_scope": ["read"]})
    
    config = LocalInferenceConfig()
    try:
        provider = LMStudioProvider(config)
    except Exception as e:
        click.echo(f"Failed to initialize provider: {e}", err=True)
        sys.exit(1)
        
    if not provider.health():
        click.echo("Error: LM Studio is unavailable. Please start it.", err=True)
        sys.exit(1)
        
    schema = {
        "type": "object",
        "properties": {
            "summary": {"type": "string"},
            "relevant_facts": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "statement": {"type": "string"},
                        "source_refs": {"type": "array", "items": {"type": "string"}}
                    },
                    "required": ["statement", "source_refs"]
                }
            },
            "unresolved_items": {"type": "array", "items": {"type": "string"}},
            "recommended_next_step": {"type": "string"},
            "confidence": {"type": "string", "enum": ["low", "medium", "high"]}
        },
        "required": ["summary", "relevant_facts", "unresolved_items", "recommended_next_step", "confidence"]
    }
    
    messages = [
        {"role": "system", "content": f"You are a local intelligence agent. Use this context strictly:\n{json.dumps(capsule.to_dict())}"},
        {"role": "user", "content": task}
    ]
    
    click.echo(f"Sending to {config.model_id} via {config.provider_type}...")
    try:
        response = provider.structured_completion(messages, schema)
        click.echo("\n--- Response ---")
        click.echo(json.dumps(response, indent=2))
        
        click.echo("\n--- Provenance ---")
        click.echo(f"Capsule ID: {capsule.capsule_id}")
        click.echo(f"Capsule Hash: {capsule.context_hash}")
        click.echo(f"Provider: {config.provider_type}")
        click.echo(f"Model: {config.model_id}")
        
    except Exception as e:
        click.echo(f"Inference Failed: {e}", err=True)
        sys.exit(1)

@cli.command("ai-status")
def ai_status():
    """Show read-only status of the local intelligence runtime (V-AI-01)."""
    from vidurai.core.providers.config import LocalInferenceConfig
    from vidurai.core.providers.openai_compatible import OpenAICompatibleLocalProvider
    from vidurai.core.providers.scheduler import InferenceScheduler

    config = LocalInferenceConfig.from_env()
    scheduler = InferenceScheduler(config)
    snap = scheduler.get_resource_snapshot()
    ram_pct = float(snap["ram_percent"])
    swap_pct = float(snap["swap_percent"])
    swap_used_gb = snap["swap_used_gb"]
    swap_total_gb = snap["swap_total_gb"]
    cb_state = str(snap["state"])

    routing_policy = "LOCAL_ONLY" if not config.allow_cloud_fallback else "CLOUD_ALLOWED"
    click.echo(f"Provider base_url: {config.base_url}")
    click.echo(f"Configured model:  {config.resolved_model_preference()}")
    click.echo(f"Enabled:           {config.enabled}")
    click.echo(f"Routing policy:    {routing_policy}")

    if not config.enabled:
        click.echo("Reachability:      disabled")
    elif not config.validate_local_binding():
        click.echo("Reachability:      unavailable (non-loopback URL blocked)")
    else:
        provider = OpenAICompatibleLocalProvider(config)
        hs = provider.health_check(timeout=3.0)
        if hs.available:
            models_str = ", ".join(hs.models) if hs.models else "(none reported)"
            click.echo(f"Reachability:      available (latency: {hs.latency_ms:.1f} ms)")
            click.echo(f"Discovered models: {models_str}")
        else:
            click.echo(f"Reachability:      unavailable ({hs.error or 'unreachable'})")

    click.echo(f"Host RAM:          {ram_pct:.1f}% (limit {config.max_memory_percent:.1f}%)")
    if swap_used_gb is not None and swap_total_gb is not None:
        click.echo(
            f"Host Swap:         {swap_pct:.1f}% ({swap_used_gb:.2f}/{swap_total_gb:.2f} GB; "
            f"limit >{config.max_swap_percent:.1f}% & >={config.min_swap_used_gb:.1f} GB)"
        )
    else:
        click.echo(f"Host Swap:         {swap_pct:.1f}% (limit >{config.max_swap_percent:.1f}%)")
    click.echo(f"Circuit breaker:   {cb_state}")


@cli.command("resume")
@click.option("--path", "project_path", default=".", help="Project path (default: current directory)")
@click.option("--branch", default=None, help="Optional branch filter")
@click.option("--budget", type=click.Choice(["small", "medium", "large"]), default="medium", help="ContextCompiler budget tier")
@click.option("--ai", "use_local_ai", is_flag=True, default=False, help="Enable optional local AI enrichment (falls back deterministically)")
@click.option("--json", "as_json", is_flag=True, default=False, help="Output machine-readable JSON")
def resume_cmd(project_path, branch, budget, use_local_ai, as_json):
    """Generate a Project Continuity Brief to resume work instantly (V-PROJ-01)."""
    from vidurai.daemon.project_intelligence.brief import ProjectIntelligenceService
    from vidurai.storage.database import MemoryDatabase

    resolved_path = os.path.abspath(project_path)
    db = MemoryDatabase()
    try:
        brief = ProjectIntelligenceService(db).get_project_brief(
            resolved_path,
            branch=branch,
            budget=budget,
            use_local_ai=use_local_ai,
        )
    finally:
        db.close()

    if as_json:
        click.echo(json.dumps(brief.to_dict(), indent=2, ensure_ascii=False))
    else:
        click.echo(brief.to_markdown())


@cli.command("decide")
@click.argument("statement")
@click.option("--path", "project_path", default=".", help="Project path (default: current directory)")
@click.option("--rationale", required=True, help="Why this decision was made")
@click.option("--rejected", default="", help="Comma-separated alternatives rejected")
@click.option("--scope", default="architecture", help="Decision scope (e.g., architecture, storage, workflow)")
@click.option("--reconsider", default=None, help="Condition under which to reconsider")
@click.option("--evidence", default="", help="Comma-separated evidence/source IDs")
@click.option("--supersedes", type=int, default=None, help="Prior decision ID superseded by this decision")
@click.option("--confirmed", is_flag=True, default=False, help="Mark decision as explicitly human-confirmed")
def decide_cmd(project_path, statement, rationale, rejected, scope, reconsider, evidence, supersedes, confirmed):
    """Record a structured ADR decision on schema v15 (V-PROJ-01)."""
    from vidurai.daemon.project_intelligence.decisions import DecisionRegistry
    from vidurai.storage.database import EpistemicViolationError, MemoryDatabase

    resolved_path = os.path.abspath(project_path)
    rejected_list = [x.strip() for x in rejected.split(",") if x.strip()]
    evidence_list = [x.strip() for x in evidence.split(",") if x.strip()]
    db = MemoryDatabase()
    try:
        dec = DecisionRegistry(db).record_decision(
            project_path=resolved_path,
            statement=statement,
            rationale=rationale,
            alternatives_rejected=rejected_list,
            scope=scope,
            reconsider_when=reconsider,
            evidence_ids=evidence_list,
            human_confirmed=confirmed,
            supersedes_id=supersedes,
            client_id="cli",
        )
    except EpistemicViolationError as e:
        click.echo(f"Blocked by epistemic firewall: {e}", err=True)
        sys.exit(1)
    except ValueError as e:
        click.echo(f"Error: {e}", err=True)
        sys.exit(1)
    finally:
        db.close()

    click.echo(json.dumps(dec.to_dict(), indent=2, ensure_ascii=False))


@cli.command("decisions")
@click.option("--path", "project_path", default=".", help="Project path (default: current directory)")
@click.option("--all", "include_all", is_flag=True, default=False, help="Include superseded decisions")
@click.option("--scope", default=None, help="Filter by decision scope")
def decisions_cmd(project_path, include_all, scope):
    """List structured project decisions (active by default; V-PROJ-01)."""
    from vidurai.daemon.project_intelligence.decisions import DecisionRegistry
    from vidurai.storage.database import MemoryDatabase

    resolved_path = os.path.abspath(project_path)
    db = MemoryDatabase()
    try:
        decs = DecisionRegistry(db).list_decisions(
            resolved_path,
            include_superseded=include_all,
            scope=scope,
        )
    finally:
        db.close()

    if not decs:
        click.echo("No decisions recorded for this project.")
        return
    for d in decs:
        sup = f" -> superseded_by #{d.superseded_by}" if d.superseded_by else ""
        click.echo(f"[#{d.decision_id}] [{d.confirmation_status}] ({d.scope}) {d.statement}{sup}")
        if d.rationale:
            click.echo(f"    Rationale: {d.rationale}")


@cli.command("init")
@click.option("--path", "project_path", default=".", help="Project path to initialize (default: current directory)")
@click.option("--json", "as_json", is_flag=True, default=False, help="Output machine-readable JSON")
def init_cmd(project_path, as_json):
    """Idempotently initialize VIDURAI_HOME, schema v15, and project registration (V-PROD-01)."""
    from vidurai.config import get_vidurai_home
    from vidurai.daemon.identity import resolve_project_identity
    from vidurai.storage.database import MemoryDatabase
    from vidurai.storage.migrations import TARGET_SCHEMA_VERSION, get_current_version

    resolved_path = os.path.abspath(project_path)
    home = get_vidurai_home()
    home.mkdir(parents=True, exist_ok=True)
    db_path = home / "memory.db"

    identity = resolve_project_identity(resolved_path)
    db = MemoryDatabase(db_path=db_path)
    try:
        pid = db.get_or_create_project(resolved_path, identity=identity if not identity.get("ambiguous") else None)
        with db.get_connection_for_reading() as conn:
            row = conn.execute(
                "SELECT project_uuid, name FROM projects WHERE id = ?",
                (pid,),
            ).fetchone()
            schema_version = get_current_version(conn)
            journal_row = conn.execute("PRAGMA journal_mode").fetchone()
            journal_mode = str(journal_row[0]).lower() if journal_row else "unknown"
    finally:
        db.close()

    project_uuid = str(row[0]) if row and row[0] else str(identity.get("project_uuid") or "")
    project_name = str(row[1]) if row and row[1] else Path(resolved_path).name

    mcp_snippet = {
        "mcpServers": {
            "vidurai": {
                "command": "vidurai",
                "args": ["mcp-gateway"],
            }
        }
    }
    payload = {
        "status": "initialized",
        "vidurai_version": __version__,
        "vidurai_home": str(home),
        "db_path": str(db_path),
        "schema_version": schema_version,
        "target_schema_version": TARGET_SCHEMA_VERSION,
        "journal_mode": journal_mode,
        "project_id": pid,
        "project_name": project_name,
        "project_path": resolved_path,
        "project_uuid": project_uuid,
        "identity_mode": "git_canonical" if not identity.get("ambiguous") else "path_alias",
        "mcp_config": mcp_snippet,
        "next_commands": [
            f'vidurai doctor --path "{resolved_path}"',
            f'vidurai decide "Adopt SQLite WAL storage" --rationale "Local-first reliability" --confirmed --path "{resolved_path}"',
            f'vidurai resume --path "{resolved_path}"',
        ],
    }

    if as_json:
        click.echo(json.dumps(payload, indent=2, ensure_ascii=False))
        return

    click.echo(f"Vidurai v{__version__} initialized.")
    click.echo(f"  VIDURAI_HOME:   {home}")
    click.echo(f"  Database:       {db_path} (schema v{schema_version}, journal={journal_mode})")
    click.echo(f"  Project:        {project_name} ({resolved_path})")
    click.echo(f"  Project UUID:   {project_uuid or '(pending git anchor)'}")
    click.echo(f"  Identity Mode:  {payload['identity_mode']}")
    click.echo("")
    click.echo("MCP Gateway Config (31-tool stdio server):")
    click.echo(json.dumps(mcp_snippet, indent=2))
    click.echo("")
    click.echo("Next steps:")
    for cmd in payload["next_commands"]:
        click.echo(f"  {cmd}")


@cli.command("doctor")
@click.option("--path", "project_path", default=".", help="Project path to inspect (default: current directory)")
@click.option("--json", "as_json", is_flag=True, default=False, help="Output machine-readable JSON")
def doctor_cmd(project_path, as_json):
    """Run read-only core, security, FTS5, local AI, and optional extras diagnostics (V-PROD-01)."""
    import importlib.util
    from vidurai.config import get_vidurai_home
    from vidurai.core.ingestion.sanitizer import PIISanitizer
    from vidurai.core.preflight import run_core_preflight
    from vidurai.core.providers.config import LocalInferenceConfig
    from vidurai.core.providers.openai_compatible import OpenAICompatibleLocalProvider
    from vidurai.core.providers.scheduler import InferenceScheduler
    from vidurai.storage.database import MemoryDatabase
    from vidurai.storage.migrations import TARGET_SCHEMA_VERSION

    home = get_vidurai_home()
    db_path = home / "memory.db"
    checks = []
    core_ok = True

    def _add_check(name: str, ok: bool, detail: str, *, required: bool = True):
        nonlocal core_ok
        if required and not ok:
            core_ok = False
        checks.append({
            "name": name,
            "status": "PASS" if ok else ("FAIL" if required else "INFO"),
            "required": required,
            "detail": detail,
        })

    # 1. Python runtime
    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    _add_check("python_runtime", sys.version_info >= (3, 12), f"Python {py_ver}", required=True)

    # 2. VIDURAI_HOME
    _add_check("vidurai_home", bool(str(home).strip()), f"{home} (exists={home.exists()})", required=True)

    # 3. Core preflight (WAL + schema v15) & FTS5 health (strictly read-only if DB exists)
    if db_path.exists():
        import sqlite3
        try:
            db = MemoryDatabase(db_path=db_path)
            try:
                pf = run_core_preflight(db)
                _add_check(
                    "core_preflight",
                    pf.status == "READY",
                    f"{pf.status}: schema={pf.db_schema_version}/{TARGET_SCHEMA_VERSION}, journal={pf.journal_mode}"
                    + (f" ({pf.reason})" if pf.reason else ""),
                    required=True,
                )
                with db.get_connection_for_reading() as conn:
                    fts_row = conn.execute(
                        "SELECT name FROM sqlite_master WHERE type='table' AND name='memories_fts'"
                    ).fetchone()
                    if fts_row is None:
                        _add_check("fts5_health", False, "memories_fts table missing", required=True)
                    else:
                        cnt = conn.execute("SELECT COUNT(*) FROM memories_fts").fetchone()[0]
                        _add_check("fts5_health", True, f"memories_fts present ({cnt} indexed rows)", required=True)
            finally:
                db.close()
        except Exception as exc:
            _add_check("core_preflight", False, f"Failed core DB check: {exc}", required=True)
            _add_check("fts5_health", False, "Skipped due to core DB failure", required=True)
    else:
        _add_check(
            "core_preflight",
            True,
            f"memory.db not yet created at {db_path} (run `vidurai init` to create)",
            required=True,
        )
        _add_check("fts5_health", True, "Skipped (database not initialized yet)", required=False)

    # 4. PIISanitizer self-check (synthetic test value — never a real secret)
    sanitizer = PIISanitizer()
    probe = "test_key=sk-" + "A" * 32
    redacted = sanitizer.clean(probe)
    sanitizer_ok = ("sk-" + "A" * 32) not in redacted
    _add_check(
        "pii_sanitizer",
        sanitizer_ok,
        f"active ({len(sanitizer.get_pattern_names())} named patterns)" if sanitizer_ok else "redaction self-check failed",
        required=True,
    )

    # 5. Optional local AI runtime + calibrated RAM/swap breaker
    config = LocalInferenceConfig.from_env()
    scheduler = InferenceScheduler(config)
    snap = scheduler.get_resource_snapshot()
    ai_detail = (
        f"base_url={config.base_url}, enabled={config.enabled}, "
        f"breaker={snap['state']}, ram={snap['ram_percent']:.1f}%, swap={snap['swap_percent']:.1f}%"
    )
    ai_available = False
    if config.enabled and config.validate_local_binding():
        hs = OpenAICompatibleLocalProvider(config).health_check(timeout=2.0)
        ai_available = hs.available
        ai_detail += f", reachable={hs.available}"
        if hs.available:
            ai_detail += f", models={len(hs.models)}, latency={hs.latency_ms:.1f}ms"
        else:
            ai_detail += f" ({hs.error or 'unreachable'})"
    _add_check("local_ai_runtime", ai_available, ai_detail, required=False)

    # 6. Optional extras inspection (zero required extras for core beta)
    extras_probes = {
        "ai": ["openai", "tiktoken", "langchain", "llama_index"],
        "local-embeddings": ["sentence_transformers", "sqlite_vec", "torch"],
        "archival": ["pandas", "pyarrow", "duckdb"],
        "ingestion": ["ijson"],
    }
    extras_status = {}
    for extra_name, mods in extras_probes.items():
        installed = all(importlib.util.find_spec(m) is not None for m in mods)
        extras_status[extra_name] = installed
        _add_check(
            f"extra:{extra_name}",
            installed,
            "installed" if installed else "not installed (optional)",
            required=False,
        )

    report = {
        "status": "OK" if core_ok else "FAIL",
        "vidurai_version": __version__,
        "target_schema_version": TARGET_SCHEMA_VERSION,
        "vidurai_home": str(home),
        "project_path": os.path.abspath(project_path),
        "checks": checks,
        "optional_extras": extras_status,
        "local_ai": {
            "base_url": config.base_url,
            "enabled": config.enabled,
            "available": ai_available,
            "circuit_breaker": str(snap["state"]),
            "ram_percent": float(snap["ram_percent"]),
            "swap_percent": float(snap["swap_percent"]),
            "swap_used_gb": snap["swap_used_gb"],
            "swap_total_gb": snap["swap_total_gb"],
        },
    }

    if as_json:
        click.echo(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        click.echo(f"Vidurai Doctor (v{__version__}, schema target v{TARGET_SCHEMA_VERSION}): {report['status']}")
        for item in checks:
            tag = f"[{item['status']}]"
            click.echo(f"  {tag:6s} {item['name']}: {item['detail']}")

    if not core_ok:
        sys.exit(1)


@cli.command("backup")
@click.option("--output", "output_path", default=None, help="Output .tar.gz path (default: $VIDURAI_HOME/backups/...)")
@click.option("--include-credentials", is_flag=True, default=False, help="Include credential/token files (OFF by default for safety)")
@click.option("--json", "as_json", is_flag=True, default=False, help="Output machine-readable JSON")
def backup_cmd(output_path, include_credentials, as_json):
    """Create a WAL-safe, SHA-256 checksummed backup of VIDURAI_HOME (V-PROD-01)."""
    from vidurai.config import get_vidurai_home
    from vidurai.core.backup import BackupError, create_backup

    home = get_vidurai_home()
    try:
        res = create_backup(home, output_path=output_path, include_credentials=include_credentials)
    except BackupError as exc:
        click.echo(f"Backup failed: {exc}", err=True)
        sys.exit(1)

    if as_json:
        click.echo(json.dumps(res.to_dict(), indent=2, ensure_ascii=False))
        return

    click.echo(f"Backup created: {res.archive_path}")
    click.echo(f"  Size:              {res.size_bytes} bytes")
    click.echo(f"  Files included:    {res.file_count}")
    click.echo(f"  Schema version:    {res.schema_version}")
    click.echo(f"  Manifest SHA-256:  {res.manifest_sha256}")
    if res.files_excluded_credentials:
        click.echo(f"  Excluded secrets:  {', '.join(res.files_excluded_credentials)}")


@cli.command("backup-restore")
@click.argument("archive_path")
@click.option("--target-home", default=None, help="Destination VIDURAI_HOME (default: current VIDURAI_HOME)")
@click.option("--force", is_flag=True, default=False, help="Allow overwriting an existing non-empty memory.db")
@click.option("--json", "as_json", is_flag=True, default=False, help="Output machine-readable JSON")
def backup_restore_cmd(archive_path, target_home, force, as_json):
    """Verify SHA-256/path-safety and restore a Vidurai backup bundle (V-PROD-01)."""
    from vidurai.config import get_vidurai_home
    from vidurai.core.backup import BackupError, restore_backup

    dest = Path(target_home) if target_home else get_vidurai_home()
    try:
        res = restore_backup(archive_path, dest, force=force)
    except BackupError as exc:
        click.echo(f"Backup restore failed: {exc}", err=True)
        sys.exit(1)

    if as_json:
        click.echo(json.dumps(res.to_dict(), indent=2, ensure_ascii=False))
        return

    click.echo(f"Backup restored to: {res.target_home}")
    click.echo(f"  Files restored:    {res.file_count}")
    click.echo(f"  Schema version:    {res.schema_version}")
    click.echo(f"  Integrity check:   {res.integrity_check}")
    if res.forced_overwrite:
        click.echo("  Overwrite:         forced (--force)")


if __name__ == '__main__':
    cli()
