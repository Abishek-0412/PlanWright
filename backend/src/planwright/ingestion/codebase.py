"""Reads a code folder: which files exist, what they define, and where a name appears. Never writes."""

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from planwright.core.errors import UnreadableFileError

_MAX_FILES = 20_000
_MAX_FILE_BYTES = 300_000
_MAX_NAMES_PER_FILE = 25
_GIT_TIMEOUT_SECONDS = 20
_SKIPPED_FOLDERS = {
    "node_modules", "dist", "build", "out", "target", "vendor", "coverage", "venv", "__pycache__",
}  # fmt: skip
_CODE_SUFFIXES = {
    ".c", ".cc", ".cpp", ".cs", ".css", ".dart", ".ex", ".go", ".graphql", ".h", ".html", ".java", ".js",
    ".jsx", ".kt", ".mjs", ".php", ".prisma", ".proto", ".py", ".rb", ".rs", ".scala", ".scss", ".sh",
    ".sql", ".svelte", ".swift", ".toml", ".ts", ".tsx", ".vue", ".yaml", ".yml",
}  # fmt: skip
_READ_BY_NAME = {"package.json", "Dockerfile", "Gemfile", "go.mod", "pom.xml", "build.gradle"}
_SECRET_FILE = re.compile(
    r"^\.env(?!\.(example|sample|template)$)|\.(pem|key|p12|pfx|jks|keystore)$|^id_(rsa|dsa|ecdsa|ed25519)"
    r"|^\.(npmrc|netrc|pgpass)$|credential|secret|service[-_]?account",
    re.IGNORECASE,
)
_IDENTIFIER = re.compile(r"[A-Za-z][\w-]*")
_DEFINITIONS = [
    re.compile(pattern, re.MULTILINE | re.IGNORECASE)
    for pattern in (
        r"^\s*create\s+table\s+(?:if\s+not\s+exists\s+)?([\w.\"]+)",
        r"\b(?:pg|mysql|sqlite)Table\(\s*[\"'](\w+)",
        r"\.((?:get|post|put|patch|delete)\(\s*[\"'`]/[^\"'`]*)",
        r"^\s*export\s+(?:default\s+)?(?:async\s+)?(?:abstract\s+)?"
        r"(?:function\*?|class|const|let|interface|type|enum)\s+(\w+)",
        r"^(?:async\s+)?(?:def|class)\s+(\w+)",
        r"^func\s+(?:\([^)]*\)\s*)?([A-Z]\w*)",
        r"^\s*pub\s+(?:async\s+)?(?:fn|struct|enum|trait)\s+(\w+)",
        r"^\s*public\s+(?:static\s+|final\s+|abstract\s+)*(?:class|interface|enum|record)\s+(\w+)",
    )
]


@dataclass(frozen=True)
class CodeFile:
    path: str
    text: str  # Empty when the file is not code or is too large to read.

    @property
    def names(self) -> list[str]:
        found = (match.group(1) for pattern in _DEFINITIONS for match in pattern.finditer(self.text))
        cleaned = (re.sub(r"\(\s*[\"'`]", " ", name).strip('"') for name in found)
        return list(dict.fromkeys(cleaned))[:_MAX_NAMES_PER_FILE]


class Codebase:
    def __init__(self, files: list[CodeFile]):
        self.files = files
        self.paths = {file.path for file in files}
        self._by_name: dict[str, list[str]] = {}
        for path in sorted(self.paths):
            self._by_name.setdefault(path.rsplit("/", 1)[-1], []).append(path)
        self._used_names = {
            _plain_name(name) for file in files for name in _IDENTIFIER.findall(f"{file.path} {file.text}")
        }

    @classmethod
    def read(cls, folder: str) -> "Codebase":
        root = resolve_code_folder(folder)
        paths = _git_files(root)
        if paths is None:
            paths = _walk_files(root)
        allowed = [path for path in sorted(set(paths)) if _is_allowed(root, path)]
        if not allowed:
            raise UnreadableFileError("There are no readable files in this folder.")
        if len(allowed) > _MAX_FILES:
            raise UnreadableFileError(
                f"This folder has more than {_MAX_FILES:,} files. Choose the project's own folder."
            )
        return cls([CodeFile(path, _read_code(root / path)) for path in allowed])

    def uses_name(self, name: str) -> bool:
        """Whether the code has exactly this name, written as snake_case, camelCase or kebab-case."""
        return _plain_name(name) in self._used_names

    def find(self, term: str, limit: int) -> list[str]:
        """Files whose path or code contains the term as a whole name, best matches first."""
        words = [re.escape(word) for word in re.split(r"[\s_-]+", term.strip()) if word]
        if not words:
            return []
        # "sync mutations" also matches sync_mutations and syncMutations, with an optional plural.
        pattern = re.compile(rf"(?<![a-z]){r'[\s_-]?'.join(words)}s?(?![a-z])", re.IGNORECASE)
        camel = re.compile(rf"{''.join(word.capitalize() for word in words)}(?![a-z])")
        hits = {}
        for file in self.files:
            count = sum(len(p.findall(file.text)) + 5 * len(p.findall(file.path)) for p in (pattern, camel))
            if count:
                hits[file.path] = count
        return sorted(hits, key=lambda path: (-hits[path], path))[:limit]

    def closest(self, path: str) -> str | None:
        """The one real file this wrong path must mean: the only file with that name."""
        same_name = self._by_name.get(path.rsplit("/", 1)[-1], [])
        return same_name[0] if len(same_name) == 1 else None

    def describe(self, about: str, max_chars: int) -> str:
        """File paths with the names they define, most relevant to the text first."""
        words = {word for word in re.findall(r"[a-z]{4,}", about.lower())}

        def relevance(file: CodeFile) -> int:
            path_words = set(re.findall(r"[a-z]{4,}", file.path.lower()))
            name_words = set(re.findall(r"[a-z]{4,}", " ".join(file.names).lower()))
            return 3 * len(words & path_words) + len(words & name_words) + 2 * bool(file.names)

        lines: list[str] = []
        size = 0
        for file in sorted(self.files, key=relevance, reverse=True):
            line = f"{file.path}: {', '.join(file.names)}" if file.names else file.path
            size += len(line) + 1
            if size > max_chars:
                lines.append(f"({len(self.files) - len(lines)} more files not listed)")
                break
            lines.append(line)
        return "\n".join(lines)


def _plain_name(name: str) -> str:
    return re.sub(r"[_-]", "", name).lower()


def resolve_code_folder(folder: str) -> Path:
    try:
        root = Path(folder.strip()).expanduser()
        if not root.is_absolute():
            raise UnreadableFileError("Enter the full path of the folder, starting with / or ~.")
        root = root.resolve()
        is_folder = root.is_dir()
    except (OSError, RuntimeError, ValueError) as error:
        raise UnreadableFileError("This path cannot be read.") from error
    if not is_folder:
        raise UnreadableFileError("There is no folder at this path.")
    if root == Path(root.anchor) or root == Path.home().resolve():
        raise UnreadableFileError("Choose the project's own folder, not the whole disk or home folder.")
    return root


def _git_files(root: Path) -> list[str] | None:
    """Files Git tracks or would add, so everything in .gitignore is left out."""
    # fsmonitor is a command that the folder's own Git settings could make this run.
    command = ["git", "-c", "core.fsmonitor=false", "ls-files", "-co", "--exclude-standard", "-z"]
    try:
        result = subprocess.run(
            command, cwd=root, capture_output=True, timeout=_GIT_TIMEOUT_SECONDS, check=True
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return [os.fsdecode(path) for path in result.stdout.split(b"\0") if path]


def _walk_files(root: Path) -> list[str]:
    paths: list[str] = []
    for folder, subfolders, names in os.walk(root):
        subfolders[:] = [name for name in subfolders if not _is_skipped_folder(name)]
        paths += [(Path(folder) / name).relative_to(root).as_posix() for name in names]
        if len(paths) > _MAX_FILES:
            break
    return paths


def _is_skipped_folder(name: str) -> bool:
    return name in _SKIPPED_FOLDERS or (name.startswith(".") and name != ".github")


def _is_allowed(root: Path, path: str) -> bool:
    *folders, name = path.split("/")
    if _SECRET_FILE.search(name) or any(_is_skipped_folder(folder) for folder in folders):
        return False
    file = root / path
    # A link could lead out of the folder, at any level of the path.
    return file.is_file() and file.resolve().is_relative_to(root) and not file.is_symlink()


def _read_code(file: Path) -> str:
    if file.suffix.lower() not in _CODE_SUFFIXES and file.name not in _READ_BY_NAME:
        return ""
    try:
        return file.read_text(errors="replace") if file.stat().st_size <= _MAX_FILE_BYTES else ""
    except OSError:
        return ""
