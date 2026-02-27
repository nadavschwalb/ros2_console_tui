"""CLI entry point for ROS2 console TUI."""

from __future__ import annotations

import curses
import threading

import click
import rclpy
from rclpy.executors import SingleThreadedExecutor

from .buffer import LogBuffer
from .filters import LogFilters, parse_severity, parse_time_filter_bound
from .node import RosoutNode
from .tui import run_tui


def _echo_startup_status(
    topic: str,
    buffer_size: int,
    severity: str,
    publisher: str,
    regex: str,
    time_after: float | None,
    time_before: float | None,
) -> None:
    click.echo("Starting ROS2 Console TUI")
    click.echo(f"Topic: {topic}")
    click.echo(f"Buffer size: {buffer_size}")
    click.echo(f"Minimum severity: {severity.upper()}")
    click.echo(f"Publisher filter: {publisher or '(any)'}")
    click.echo(f"Regex filter: {regex or '(none)'}")
    click.echo(
        "Time window: "
        f"[{time_after if time_after is not None else '-inf'}, "
        f"{time_before if time_before is not None else '+inf'}]"
    )
    click.echo("Launching TUI...")


@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.option(
    "--topic",
    default="/rosout",
    show_default=True,
    help="ROS2 topic for log messages.",
)
@click.option(
    "--buffer-size",
    default=2000,
    show_default=True,
    type=int,
    help="Maximum number of buffered log entries.",
)
@click.option(
    "--regex",
    default="",
    show_default=True,
    help="Regex filter applied to message content.",
)
@click.option(
    "--severity",
    default="DEBUG",
    show_default=True,
    help="Minimum severity: DEBUG|INFO|WARN|ERROR|FATAL.",
)
@click.option(
    "--publisher",
    default="",
    show_default=True,
    help="Exact publisher name filter.",
)
@click.option(
    "--time-after",
    default=None,
    type=str,
    help="Lower time bound: local HH[:MM[:SS[.ss]]] or epoch seconds.",
)
@click.option(
    "--time-before",
    default=None,
    type=str,
    help="Upper time bound: local HH[:MM[:SS[.ss]]] or epoch seconds.",
)
def main(
    topic: str,
    buffer_size: int,
    regex: str,
    severity: str,
    publisher: str,
    time_after: str | None,
    time_before: str | None,
) -> None:
    """Run the ROS2 console TUI app."""
    try:
        min_severity = parse_severity(severity)
    except ValueError as exc:
        raise click.BadParameter(str(exc), param_hint="--severity") from exc
    try:
        buffer = LogBuffer(max_size=buffer_size)
    except ValueError as exc:
        raise click.BadParameter(str(exc), param_hint="--buffer-size") from exc
    try:
        time_start = (
            parse_time_filter_bound(time_after)
            if time_after is not None
            else None
        )
    except ValueError as exc:
        raise click.BadParameter(str(exc), param_hint="--time-after") from exc
    try:
        time_end = (
            parse_time_filter_bound(time_before)
            if time_before is not None
            else None
        )
    except ValueError as exc:
        raise click.BadParameter(str(exc), param_hint="--time-before") from exc
    filters = LogFilters(
        min_severity=min_severity,
        time_start=time_start,
        time_end=time_end,
    )
    if publisher:
        filters.publishers.add(publisher)
    try:
        filters.set_regex(regex)
    except ValueError as exc:
        raise click.BadParameter(str(exc), param_hint="--regex") from exc

    _echo_startup_status(
        topic=topic,
        buffer_size=buffer_size,
        severity=severity,
        publisher=publisher,
        regex=regex,
        time_after=time_start,
        time_before=time_end,
    )
    rclpy.init()
    node = RosoutNode(topic=topic, buffer=buffer)
    executor = SingleThreadedExecutor()
    executor.add_node(node)
    spin_thread = threading.Thread(target=executor.spin, daemon=True)
    spin_thread.start()
    try:
        curses.wrapper(run_tui, node, buffer, filters)
    finally:
        executor.shutdown()
        node.destroy_node()
        rclpy.shutdown()
        spin_thread.join(timeout=1.0)
