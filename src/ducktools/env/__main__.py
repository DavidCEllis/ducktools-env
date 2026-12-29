# ducktools.env
# MIT License
#
# Copyright (c) 2024 David C Ellis
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.
import sys
import os

import argparse

from collections.abc import Callable, Generator, Iterable

from ducktools.lazyimporter import LazyImporter, FromImport

from ducktools.env import __version__, PROJECT_NAME
from ducktools.env.exceptions import EnvError

_laz = LazyImporter(
    [
        FromImport("ducktools.env.manager", "Manager"),
        FromImport("ducktools.env.environment_specs", "EnvironmentSpec"),
    ]
)


class FixedArgumentParser(argparse.ArgumentParser):
    """
    The builtin argument parser uses shutil to figure out the terminal width
    to display help info. This one replaces the function that calls help info
    and plugs in a value for width.

    This prevents the unnecessary import.
    """
    def _get_formatter(self, file=None):
        # Calculate width
        try:
            columns = int(os.environ['COLUMNS'])
        except (KeyError, ValueError):
            try:
                size = os.get_terminal_size()
            except (AttributeError, ValueError, OSError):
                # get_terminal_size unsupported
                columns = 80
            else:
                columns = size.columns

        # noinspection PyArgumentList
        formatter = self.formatter_class(prog=self.prog, width=columns-2)
        if sys.version_info >= (3, 15):
            formatter._set_color(self.color, file=file)

        return formatter


def get_parser(prog, exit_on_error=True) -> FixedArgumentParser:
    parser = FixedArgumentParser(
        prog=prog,
        description="Script runner and bundler for scripts with inline dependencies",
        exit_on_error=exit_on_error,
    )

    parser.add_argument("-V", "--version", action="version", version=__version__)

    subparsers = parser.add_subparsers(dest="command", required=True)

    # 'run' command and args
    run_parser = subparsers.add_parser(
        "run",
        help="Launch the provided python script with inline dependencies",
    )

    run_parser.add_argument("script_filename", help="Path to the script to run")
    run_parser.add_argument(
        "script_args",
        nargs="*",
        help="Arguments to pass on to the script",
    )

    run_lock_group = run_parser.add_mutually_exclusive_group()
    run_lock_group.add_argument(
        "--with-lock",
        help="Include a lockfile to use when running the script",
        action="store"
    )
    run_lock_group.add_argument(
        "--generate-lock",
        help="Generate a lockfile based on the dependencies in the script",
        action="store_true",
    )

    # 'bundle' command and args
    bundle_parser = subparsers.add_parser(
        "bundle",
        help="Bundle the provided python script with inline dependencies into a python zipapp",
    )

    bundle_parser.add_argument(
        "script_filename",
        help="Path to the script to bundle into a zipapp",
    )
    bundle_parser.add_argument(
        "--compress",
        help="Compress the resulting zipapp archive",
        action="store_true",
    )
    bundle_parser.add_argument(
        "-o", "--output",
        help="Output to given filename",
        action="store",
    )

    bundle_lock_group = bundle_parser.add_mutually_exclusive_group()
    bundle_lock_group.add_argument(
        "--with-lock",
        help="Include a lockfile to use when running the script",
        action="store"
    )
    bundle_lock_group.add_argument(
        "--generate-lock",
        help="Generate a lockfile to use when unbundling",
        action="store_true"
    )

    # 'register' command and args
    register_parser = subparsers.add_parser(
        "register",
        help="Register scripts to be run by name",
    )
    register_parser.add_argument(
        "script_filename",
        action="store",
        help="Path to the script to register or name of the script to unregister",
    )
    register_parser.add_argument(
        "--remove",
        action="store_true",
        help="Uninstall registered script",
    )
    register_parser.add_argument(
        "-n", "--name",
        action="store",
        help="Register the script with a different name to the filename"
    )

    # 'generate_lock' command and args
    generate_lock_parser = subparsers.add_parser(
        "generate_lock",
        help="Generate a lockfile based on inline dependencies in a script",
    )

    generate_lock_parser.add_argument(
        "script_filename",
        help="Path to the script to use to generate a lockfile",
    )

    generate_lock_parser.add_argument(
        "-o", "--output",
        help="Output to given filename",
    )

    # 'clear_cache' command and args
    clear_cache_parser = subparsers.add_parser(
        "clear_cache",
        help="clear the temporary environment cache folder",
    )

    clear_cache_parser.add_argument(
        "--full",
        action="store_true",
        help="clear the full ducktools/env application folder",
    )

    # 'rebuild_env' command and args
    create_zipapp_parser = subparsers.add_parser(
        "rebuild_env",
        help="Recreate the ducktools-env library cache from the installed package",
    )

    create_zipapp_parser.add_argument(
        "--zipapp",
        action="store_true",
        help="Also create the portable ducktools-env.pyz zipapp",
    )

    list_parser = subparsers.add_parser(
        "list",
        help="List the Python virtual environments and scripts managed by ducktools-env",
    )

    list_type_group = list_parser.add_mutually_exclusive_group()
    list_type_group.add_argument(
        "--temp",
        action="store_true",
        help="Only list temporary environments",
    )
    list_type_group.add_argument(
        "--app",
        action="store_true",
        help="Only list application environments",
    )
    list_type_group.add_argument(
        "--scripts",
        action="store_true",
        help="Only list registered scripts"
    )

    delete_parser = subparsers.add_parser(
        "delete_env",
        help="Delete a specific environment by name",
    )

    delete_parser.add_argument(
        "environment_name",
        help="Name of the environment to delete",
    )

    # Temporary migrate argument
    if sys.platform != "win32":
        migrate = subparsers.add_parser(
            "migrate",
            help="migrate old ducktools-env folder"
        )

        migrate_mode = migrate.add_mutually_exclusive_group()
        migrate_mode.add_argument("--overwrite", action="store_true")
        migrate_mode.add_argument("--delete", action="store_true")

    return parser


def get_columns(
    *,
    data: Iterable,
    headings: list[str],
    attributes: list[str],
    getter: Callable[[object, str], str] = getattr,
) -> Generator[str]:
    """
    A helper function to generate a table to print with correct column widths

    :param data: input data
    :param headings: headings for the top of the table
    :param attributes: attribute names to use for each column
    :param getter: attribute getter function (ex: getattr, dict.get)
    :return: Generator of column lines
    """
    if len(headings) != len(attributes):
        raise TypeError("Must be the same number of headings as attributes")

    widths = {
        f"{attrib}": len(head) for attrib, head in zip(attributes, headings)
    }

    data_rows = []
    for d in data:
        row = []
        for attrib in attributes:
            d_text = f"{getter(d, attrib)}"
            d_len = len(d_text)
            widths[f"{attrib}"] = max(widths[attrib], d_len)
            row.append(d_text)
        data_rows.append(row)

    yield (
        "| "
        + " | ".join(f"{head:<{widths[attrib]}}"
                     for head, attrib in zip(headings, attributes))
        + " |"
    )
    yield (
        "| "
        + " | ".join("-" * widths[attrib]
                     for attrib in attributes)
        + " |"
    )

    for row in data_rows:
        yield (
            "| "
            + " | ".join(f"{item:<{widths[attrib]}}"
                         for item, attrib in zip(row, attributes))
            + " |"
        )


def run_command(manager, args):
    # Split on existence of the command as a file, if the file exists run it
    # Otherwise look for it in the registered scripts database

    if os.path.isfile(args.script_filename):
        returncode = manager.run_script(
            script_path=args.script_filename,
            script_args=args.script_args,
            generate_lock=args.generate_lock,
            lock_path=args.with_lock,
        )
    else:
        returncode = manager.run_registered_script(
            script_name=args.script_filename,
            script_args=args.script_args,
            generate_lock=args.generate_lock,
            lock_path=args.with_lock,
        )

    return returncode


def bundle_command(manager, args):
    manager.create_bundle(
        script_path=args.script_filename,
        with_lock=args.with_lock,
        generate_lock=args.generate_lock,
        output_file=args.output,
        compressed=args.compress,
    )

    return 0


def register_command(manager, args):
    if args.remove:
        # filename should just be the script name, but it's awkward to change this
        manager.remove_registered_script(
            script_name=args.script_filename,
        )
    else:
        manager.register_script(
            script_path=args.script_filename,
            script_name=args.name,
        )

    return 0


def generate_lock_command(manager, args):
    lock_path = manager.generate_lockfile(
        script_path=args.script_filename,
        lockfile_path=args.output,
    )
    print(f"Lockfile generated at '{lock_path}'")

    return 0


def clear_cache_command(manager, args):
    if args.full:
        manager.clear_project_folder()
    else:
        manager.clear_temporary_cache()

    return 0


def rebuild_env_command(manager, args):
    manager.build_env_folder()
    if args.zipapp:
        manager.build_zipapp()

    return 0


def list_command(manager, args):
    has_data = False
    show_temp = args.temp or not (args.app or args.scripts)
    show_app = args.app or not (args.scripts or args.temp)
    show_scripts = args.scripts or not (args.app or args.temp)

    if (envs := manager.temp_catalogue.environments) and show_temp:
        has_data = True
        print("Temporary Environments")
        print("======================")
        formatted = get_columns(
            data=envs.values(),
            headings=["Name", "Last Used"],
            attributes=["name", "last_used_simple"],
        )
        for line in formatted:
            print(line)
        if not args.temp:
            # newline if not exclusive
            print()

    if (envs := manager.app_catalogue.environments) and show_app:
        has_data = True
        print("Application Environments")
        print("========================")
        formatted = get_columns(
            data=envs.values(),
            headings=["Owner / Name", "Last Used"],
            attributes=["name", "last_used_simple"],
        )
        for line in formatted:
            print(line)
        if not args.app:
            # newline if not exclusive
            print()

    if (scripts := manager.script_registry.list_registered_scripts()) and show_scripts:
        has_data = True
        print("Registered Scripts")
        print("==================")

        formatted = get_columns(
            data=scripts,
            headings=["Script Name", "Path"],
            attributes=["name", "path"],
        )
        for line in formatted:
            print(line)
        print()

    if has_data is False:
        print("No environments or scripts managed by ducktools-env")

    return 0


def delete_env_command(manager, args):
    envname = args.environment_name
    if envname in manager.temp_catalogue.environments:
        manager.temp_catalogue.delete_env(envname)
        print(f"Temporary environment {envname!r} deleted")
    elif envname in manager.app_catalogue.environments:
        manager.app_catalogue.delete_env(envname)
        print(f"Application environment {envname!r} deleted")
    else:
        print(f"Environment {envname!r} not found")

    return 0


def migrate_command(manager, args):
    from .platform_paths import PACKAGE_SUBFOLDER, migrate_old_env
    folder_base = os.path.join(manager.project_name, PACKAGE_SUBFOLDER)
    if args.overwrite:
        mode = "overwrite"
    elif args.delete:
        mode = "delete"
    else:
        mode = "error"

    migrate_old_env(folder_base, mode=mode)
    return 0


def main_command() -> int:
    executable_name = os.path.splitext(os.path.basename(sys.executable))[0]

    if __name__ == "__main__":
        command = f"{executable_name} -m ducktools.env"
    else:
        command = os.path.basename(sys.argv[0])

    parser = get_parser(prog=command)
    args, unknown = parser.parse_known_args()

    if unknown:
        # "run" needs to be able to handle ambiguous arguments
        # ie: things that look like positional args should be passed on.
        # This should only be done for arguments placed *after* the script name
        if args.command == "run":
            raw_args = sys.argv[1:]
            _script_args = raw_args.index(args.script_filename) + 1
            new_args = [*raw_args[:_script_args], "--", *raw_args[_script_args:]]
            # re-parse
            args = parser.parse_args(new_args)
        else:
            unknown_s = " ".join(unknown)
            parser.error(f"unrecognised arguments: {unknown_s}")

    # Create a manager
    manager = _laz.Manager(
        project_name=PROJECT_NAME,
        command=command,
    )

    match args.command:
        case "run":
            return run_command(manager, args)
        case "bundle":
            return bundle_command(manager, args)
        case "register":
            return register_command(manager, args)
        case "generate_lock":
            return generate_lock_command(manager, args)
        case "clear_cache":
            return clear_cache_command(manager, args)
        case "rebuild_env":
            return rebuild_env_command(manager, args)
        case "list":
            return list_command(manager, args)
        case "delete_env":
            return delete_env_command(manager, args)
        case "migrate":
            return migrate_command(manager, args)
        case _:
            raise RuntimeError(f"Invalid Command {args.command!r}")


def main() -> int:
    try:
        result = main_command()
    except (RuntimeError, EnvError) as e:
        errors = "\n".join(e.args) + "\n"
        if sys.stderr:
            sys.stderr.write(errors)
        return 1
    return result


if __name__ == "__main__":
    sys.exit(main())
