PROJECT_CONTEXT.md

This file is the authoritative description of architecture, constraints, and design goals for this repository.
All generated code must conform to this document.

Project Overview
Name

ros2-console-tui

Purpose

A terminal-based TUI application that replicates the core functionality of the ROS2 rqt_console, but entirely inside the terminal.

It subscribes to a ROS2 log message topic (default /rosout) and displays log messages live with filtering and color support.

This is a lightweight developer tool intended for fast log inspection without GUI dependencies.

Goals

The system must:

Subscribe to a ROS2 log message topic

Default topic: /rosout

CLI argument allows overriding topic

Display log messages live in a terminal TUI

Colorize messages by severity:

ERROR → red

WARN → yellow

INFO → white

DEBUG → blue

Support filtering:

By publisher name (selectable from TUI)

By regex match on message content

By severity

By time (before / after / start / finish window)

Support message buffering:

Configurable maximum context size

Old messages discarded when buffer exceeds size

Support pausing:

Pause may unsubscribe or simply stop rendering

It is acceptable to lose messages while paused

Provide a CLI tool installed via setup.py:

Entry point script

Optional --topic argument

Non-Goals

No GUI.

No multiple pages or complex menus.

Single-page TUI only.

If ROS2 is not installed or not sourced, the application may fail.

No persistent logging.

No advanced message replay.

No dependency on rqt.

Tech Stack
Language

Python 3.10+

Frameworks

ROS2 (rclpy)

ament_python package

setuptools (setup.py entry points)

Allowed Libraries

rclpy

use click not argparse

std_msgs

rosgraph_msgs

Python standard library

A lightweight TUI framework (e.g. curses or textual)

Avoid heavy GUI frameworks.

Architecture
Package Type

Classic ROS2 ament_python package.

Repository Structure
ros2_console_tui/
│
├── ros2_console_tui/
│   ├── __init__.py
│   ├── node.py              # ROS2 subscription logic
│   ├── tui.py               # TUI rendering + interaction
│   ├── filters.py           # Filtering logic
│   ├── buffer.py            # Message buffer management
│   └── cli.py               # Entry point
│
├── resource/
│
├── package.xml
├── setup.py
├── setup.cfg
└── README.md
Design Principles

Clear separation of concerns:

ROS2 Node logic separate from TUI rendering

Filtering logic isolated

Buffer management isolated

No global mutable state.

Explicit ownership of data.

TUI must not block the ROS2 spin loop.

Thread-safe buffer access if multi-threaded.

Keep implementation simple and maintainable.

Data Model

Incoming messages are expected to be:

rcl_interfaces/msg/Log

Fields of interest:

stamp

level

name (publisher)

msg

file

function

line

Internally normalize into a simple Python dataclass:

from dataclasses import dataclass

@dataclass
class LogEntry:
    timestamp: float
    severity: int
    publisher: str
    message: str
Filtering Model

Filters must be composable and independent.

Supported filters:

Severity filter

Publisher filter

Regex filter

Time window filter

Filtering order:

Time

Severity

Publisher

Regex

All filters are optional.

Filtering logic must be independent from TUI rendering.

Buffer Model

Ring buffer (bounded list)

Configurable max size

When full → discard oldest entries

O(1) append

Efficient redraw of visible window

CLI Interface

Installed entry point:

ros2-console-tui

Arguments:

--topic /custom_topic
--buffer-size 1000
--regex "pattern"
--severity INFO

All arguments optional.
Sane defaults must exist.

TUI Requirements

Single page only.

Scrollable log view.

Status bar at bottom showing:

Topic

Active filters

Buffer size

Pause state

Minimal keyboard shortcuts:

p → pause/resume

q → quit

/ → set regex filter

s → severity filter

n → publisher filter

Keep interaction simple and minimal.

Error Handling

If topic does not exist → log warning but keep running.

If ROS2 not sourced → allow failure.

No silent failures.

Clear user-facing error messages when possible.

Optimization Goals

When generating code:

Prefer clarity over cleverness.

Prefer small, testable components.

Avoid over-engineering.

Avoid unnecessary abstractions.

Keep dependencies minimal.

Follow ROS2 Python conventions.

Do not introduce new frameworks unless requested.

If unsure:

Do not invent new architecture.

Ask for clarification instead of guessing.

Anti-Patterns

No monolithic single-file implementation.

No blocking UI loop that prevents ROS spinning.

No global singleton node.

No tight coupling between filter logic and UI rendering.

No hardcoded severity numbers.

No magic constants without explanation.

Future Extensions (Not Required Now)

Save filtered logs to file

Multi-topic support

Search history

Log level toggles via shortcuts

Persistent configuration

Do NOT implement these unless explicitly requested.