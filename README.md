# ros2-console-tui

Terminal ROS2 log viewer for `rcl_interfaces/msg/Log` topics (for example `/rosout`).

## Requirements

- ROS2 installed and sourced
- Python 3.10+

## Build and install (ROS workspace)

From the workspace root:

```bash
colcon build --packages-select ros2_console_tui
source install/setup.bash
```

## Run

After sourcing `install/setup.bash`, available launch commands are:

```bash
ros2-console-tui
ros2_console_tui
ros2 run ros2_console_tui ros2-console-tui
```

If your shell does not resolve `ros2-console-tui`, run it directly:

```bash
install/ros2_console_tui/bin/ros2-console-tui
```

## CLI options

```bash
ros2-console-tui --help
```

Main options:

- `--topic` (default: `/rosout`)
- `--buffer-size` (default: `2000`)
- `--regex`
- `--severity` (`DEBUG|INFO|WARN|ERROR|FATAL`)
- `--publisher`
- `--time-after` (local `HH[:MM[:SS[.ss]]]` or epoch seconds, inclusive)
- `--time-before` (local `HH[:MM[:SS[.ss]]]` or epoch seconds, inclusive)

## Time filter examples

Show logs after local 14:30:00:

```bash
ros2-console-tui --time-after 14:30:00
```

Show logs between local times (today):

```bash
ros2-console-tui --time-after 09:15 --time-before 11:45:30.50
```

Show logs only up to local 17:00:

```bash
ros2-console-tui --time-before 17
```

Epoch seconds are still accepted:

```bash
ros2-console-tui --time-after 1700000000 --time-before 1700003600
```

In the TUI, press `t` and enter:

```text
start
start,end
,end
```

Examples:

- `09:30` (keep messages after local 09:30:00)
- `09:30,11:00`
- `14,` (interpreted as `14:00:00`, no upper bound)
- `,17:45:30.25` (no lower bound)
- `1700000000,1700003600`
- empty input clears the time filter

Partial local times are rounded down:

- `14` -> `14:00:00`
- `14:07` -> `14:07:00`

## TUI controls

- `q` quit
- `j/k` or arrow keys move selection
- `g/G` top/bottom
- `p` pause updates
- `c` clear buffer
- `/` regex filter prompt
- `s` severity prompt
- `t` time window prompt
- `n` publisher picker panel
- `o` topic picker panel

Publisher/topic picker panels:

- `j/k` or arrow keys move
- `Enter` toggle publisher / switch topic
- `Esc` closes panel
