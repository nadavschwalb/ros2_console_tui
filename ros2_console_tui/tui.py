"""Curses-based terminal UI for live ROS2 logs."""

from __future__ import annotations

import curses
from datetime import datetime

from rcl_interfaces.msg import Log

from .buffer import LogBuffer, LogEntry
from .filters import (
    LogFilters,
    SEVERITY_LABELS,
    parse_severity,
    parse_time_filter_bound,
)
from .node import RosoutNode


SEVERITY_KEYS = {
    ord("1"): Log.DEBUG,
    ord("2"): Log.INFO,
    ord("3"): Log.WARN,
    ord("4"): Log.ERROR,
    ord("5"): Log.FATAL,
}


def _trim(text: str, width: int) -> str:
    if width <= 0:
        return ""
    if len(text) <= width:
        return text
    return text[: max(0, width - 3)] + "..."


def _prompt_line(stdscr: curses.window, prompt: str, existing: str) -> str:
    height, width = stdscr.getmaxyx()
    if height <= 0 or width <= 0:
        return existing
    y = max(0, height - 1)
    max_x = max(0, width - 1)
    input_x = min(len(prompt), max_x)
    max_input_len = max(1, width - input_x - 1)
    stdscr.nodelay(False)
    curses.echo()
    raw = b""
    try:
        stdscr.move(y, 0)
        stdscr.clrtoeol()
        stdscr.addstr(y, 0, _trim(f"{prompt}{existing}", max_x))
        stdscr.move(y, input_x)
        stdscr.refresh()
        raw = stdscr.getstr(
            y,
            input_x,
            max_input_len,
        )
    except curses.error:
        return existing
    finally:
        curses.noecho()
        stdscr.nodelay(True)
    try:
        return raw.decode("utf-8").strip()
    except UnicodeDecodeError:
        return existing


def _parse_optional_time(value: str) -> float | None:
    value = value.strip()
    if not value:
        return None
    return parse_time_filter_bound(value)


def _parse_time_window_input(response: str) -> tuple[float | None, float | None]:
    """Parse time prompt input.

    Accepted forms:
    - `start`
    - `,end`
    - `start,end`
    """
    text = response.strip()
    if not text:
        return None, None
    if "," in text:
        start_text, end_text = text.split(",", maxsplit=1)
        return _parse_optional_time(start_text), _parse_optional_time(end_text)
    return _parse_optional_time(text), None


def _severity_color(severity: int) -> int:
    if severity >= Log.ERROR:
        return 4
    if severity >= Log.WARN:
        return 3
    if severity >= Log.INFO:
        return 2
    return 1


def _collect_publishers(entries: list[LogEntry]) -> list[str]:
    publishers = sorted(
        {entry.publisher for entry in entries if entry.publisher}
    )
    return publishers


def _collect_publisher_options(
    entries: list[LogEntry], selected_publishers: set[str]
) -> list[str]:
    return sorted(set(_collect_publishers(entries)) | set(selected_publishers))


def _collect_topic_options(node: RosoutNode) -> list[str]:
    topics = set(node.list_log_topics())
    if node.topic:
        topics.add(node.topic)
    return sorted(topics)


def _draw_selector_panel(
    stdscr: curses.window,
    height: int,
    width: int,
    title: str,
    empty_text: str,
    footer_text: str,
    items: list[str],
    marked_items: set[str],
    current_index: int,
) -> None:
    if width < 12 or height < 6:
        return

    panel_x = 0
    panel_y = 1
    panel_width = min(max(width // 2, 28), max(12, width - 1))
    panel_height = min(max(6, height - 3), max(6, height - panel_y - 1))
    inner_width = max(1, panel_width - 2)
    list_top = panel_y + 2
    list_height = max(1, panel_height - 3)

    # Panel background + border.
    for y in range(panel_y, panel_y + panel_height):
        if y >= height:
            break
        stdscr.addstr(
            y,
            panel_x,
            " " * min(panel_width, width - panel_x),
            curses.A_REVERSE,
        )
    stdscr.addstr(
        panel_y,
        panel_x,
        _trim(
            f"+ {title} " + "-" * max(0, inner_width - len(title) - 4) + "+",
            panel_width,
        ),
        curses.A_REVERSE,
    )

    if not items:
        stdscr.addstr(
            list_top,
            panel_x + 1,
            _trim(empty_text, inner_width),
            curses.A_REVERSE,
        )
        stdscr.addstr(
            panel_y + panel_height - 1,
            panel_x + 1,
            _trim(footer_text, inner_width),
            curses.A_REVERSE,
        )
        return

    start = max(0, current_index - list_height + 1)
    start = min(start, max(0, len(items) - list_height))
    visible = items[start : start + list_height]
    for row, item in enumerate(visible):
        idx = start + row
        marker = "x" if item in marked_items else " "
        line = f"[{marker}] {item}"
        style = curses.A_REVERSE
        if idx == current_index:
            style |= curses.A_BOLD
        stdscr.addstr(
            list_top + row,
            panel_x + 1,
            _trim(line, inner_width),
            style,
        )

    stdscr.addstr(
        panel_y + panel_height - 1,
        panel_x + 1,
        _trim(footer_text, inner_width),
        curses.A_REVERSE,
    )


def run_tui(
    stdscr: curses.window,
    node: RosoutNode,
    buffer: LogBuffer,
    filters: LogFilters,
) -> None:
    """Run interactive TUI loop."""
    curses.curs_set(0)
    stdscr.nodelay(True)
    stdscr.timeout(100)
    curses.use_default_colors()
    curses.start_color()
    curses.init_pair(1, curses.COLOR_BLUE, -1)
    curses.init_pair(2, curses.COLOR_WHITE, -1)
    curses.init_pair(3, curses.COLOR_YELLOW, -1)
    curses.init_pair(4, curses.COLOR_RED, -1)

    selected = 0
    status_message = ""
    publisher_picker_active = False
    publisher_picker_index = 0
    topic_picker_active = False
    topic_picker_index = 0
    while True:
        all_entries = buffer.snapshot()
        entries = filters.apply(all_entries)
        publisher_options = _collect_publisher_options(
            all_entries,
            filters.active_publishers(),
        )
        topic_options = _collect_topic_options(node)
        if publisher_options:
            publisher_picker_index = max(
                0, min(publisher_picker_index, len(publisher_options) - 1)
            )
        else:
            publisher_picker_index = 0
        if topic_options:
            topic_picker_index = max(
                0, min(topic_picker_index, len(topic_options) - 1)
            )
        else:
            topic_picker_index = 0
        if not entries:
            selected = 0
        else:
            selected = max(0, min(selected, len(entries) - 1))

        stdscr.erase()
        height, width = stdscr.getmaxyx()

        list_top = 0
        footer_top = max(0, height - 3)
        list_height = max(1, footer_top - list_top)
        start = max(0, selected - list_height + 1)
        visible = entries[start : start + list_height]

        for idx, entry in enumerate(visible):
            y = list_top + idx
            is_selected = (start + idx) == selected
            stamp = datetime.fromtimestamp(
                entry.timestamp
            ).strftime("%H:%M:%S.%f")[:-3]
            severity = SEVERITY_LABELS.get(entry.severity, str(entry.severity))
            prefix = ">" if is_selected else " "
            line = (
                f"{prefix} {stamp} [{severity:<5}] "
                f"[{entry.publisher}] {entry.message}"
            )
            style = curses.color_pair(_severity_color(entry.severity))
            if is_selected:
                style |= curses.A_BOLD
            stdscr.addstr(y, 0, _trim(line, width - 1), style)

        selected_details = "No logs yet. Waiting for messages."
        if entries:
            entry = entries[selected]
            selected_details = (
                f"{entry.file_name}:{entry.line_number} "
                f"{entry.function_name}"
            )
        stdscr.addstr(
            footer_top,
            0,
            _trim(selected_details, width - 1),
            curses.A_DIM,
        )

        status = (
            f"topic={node.topic} | {filters.summary()} | "
            f"buffer={len(buffer)}/{buffer.max_size} | paused={node.paused}"
        )
        stdscr.addstr(
            max(0, height - 2),
            0,
            _trim(status, width - 1),
            curses.A_REVERSE,
        )

        help_text = (
            "q quit | p pause | / regex | s severity | n publisher | t time | "
            "o topic | c clear | j/k move"
        )
        if status_message:
            help_text = f"{help_text} | {status_message}"
        stdscr.addstr(
            max(0, height - 1),
            0,
            _trim(help_text, width - 1),
            curses.A_REVERSE,
        )
        if publisher_picker_active:
            _draw_selector_panel(
                stdscr,
                height,
                width,
                "Publisher Filter",
                "No publishers discovered",
                "Enter toggle | arrows/jk move | Esc/n close",
                publisher_options,
                filters.active_publishers(),
                publisher_picker_index,
            )
        elif topic_picker_active:
            _draw_selector_panel(
                stdscr,
                height,
                width,
                "Topic Picker",
                "No log topics discovered",
                "Enter switch | arrows/jk move | Esc/o close",
                topic_options,
                {node.topic},
                topic_picker_index,
            )
        stdscr.refresh()
        status_message = ""

        key = stdscr.getch()
        if key == -1:
            continue
        if publisher_picker_active:
            if key in (ord("n"), 27):
                publisher_picker_active = False
                continue
            if key in (curses.KEY_LEFT, curses.KEY_UP, ord("j")) and publisher_options:
                publisher_picker_index = (
                    publisher_picker_index - 1
                ) % len(publisher_options)
                continue
            if key in (curses.KEY_RIGHT, curses.KEY_DOWN, ord("k")) and publisher_options:
                publisher_picker_index = (
                    publisher_picker_index + 1
                ) % len(publisher_options)
                continue
            if key in (10, 13, curses.KEY_ENTER) and publisher_options:
                publisher = publisher_options[publisher_picker_index]
                filters.toggle_publisher(publisher)
                if publisher in filters.active_publishers():
                    status_message = f"Publisher enabled: {publisher}"
                else:
                    status_message = f"Publisher disabled: {publisher}"
                selected = 0
                continue
            continue
        if topic_picker_active:
            if key in (ord("o"), 27):
                topic_picker_active = False
                continue
            if key in (curses.KEY_LEFT, curses.KEY_UP, ord("j")) and topic_options:
                topic_picker_index = (
                    topic_picker_index - 1
                ) % len(topic_options)
                continue
            if key in (curses.KEY_RIGHT, curses.KEY_DOWN, ord("k")) and topic_options:
                topic_picker_index = (
                    topic_picker_index + 1
                ) % len(topic_options)
                continue
            if key in (10, 13, curses.KEY_ENTER) and topic_options:
                next_topic = topic_options[topic_picker_index]
                switched = node.switch_topic(next_topic)
                if not switched:
                    status_message = f"Topic unchanged: {node.topic}"
                    continue
                buffer.clear()
                selected = 0
                stdscr.erase()
                stdscr.refresh()
                status_message = f"Switched topic to {node.topic}"
                topic_picker_active = False
                continue
            continue
        if key in (ord("q"), 27):
            return
        if key in (curses.KEY_DOWN, ord("j")) and entries:
            selected = min(len(entries) - 1, selected + 1)
            continue
        if key in (curses.KEY_UP, ord("k")) and entries:
            selected = max(0, selected - 1)
            continue
        if key == ord("g"):
            selected = 0
            continue
        if key == ord("G") and entries:
            selected = len(entries) - 1
            continue
        if key == ord("p"):
            node.paused = not node.paused
            continue
        if key == ord("c"):
            buffer.clear()
            selected = 0
            continue
        if key == ord("o"):
            topic_picker_active = True
            publisher_picker_active = False
            if not topic_options:
                status_message = "No log topics discovered"
                continue
            if node.topic in topic_options:
                topic_picker_index = topic_options.index(node.topic)
            else:
                topic_picker_index = 0
            continue
        if key in SEVERITY_KEYS:
            filters.min_severity = SEVERITY_KEYS[key]
            continue
        if key == ord("/"):
            regex = _prompt_line(
                stdscr,
                "Regex (empty clears): ",
                filters.regex_text,
            )
            try:
                filters.set_regex(regex)
            except ValueError:
                status_message = "Invalid regex"
            continue
        if key == ord("s"):
            response = _prompt_line(
                stdscr,
                "Severity DEBUG|INFO|WARN|ERROR|FATAL: ",
                SEVERITY_LABELS.get(filters.min_severity, "DEBUG"),
            )
            try:
                filters.min_severity = parse_severity(response)
            except ValueError:
                status_message = "Invalid severity"
            continue
        if key == ord("n"):
            publisher_picker_active = True
            topic_picker_active = False
            if not publisher_options:
                status_message = "No publishers discovered yet"
                continue
            active_publishers = filters.active_publishers()
            if active_publishers:
                for idx, publisher in enumerate(publisher_options):
                    if publisher in active_publishers:
                        publisher_picker_index = idx
                        break
            else:
                publisher_picker_index = 0
            continue
        if key == ord("t"):
            response = _prompt_line(
                stdscr,
                "Time start[,end] or ,end (HH[:MM[:SS[.ss]]] or epoch): ",
                "",
            )
            if not response:
                filters.time_start = None
                filters.time_end = None
                continue
            try:
                filters.time_start, filters.time_end = _parse_time_window_input(
                    response
                )
            except ValueError as exc:
                status_message = str(exc)
