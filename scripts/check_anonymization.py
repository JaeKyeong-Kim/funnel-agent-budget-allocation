from __future__ import annotations

import argparse
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]

TEXT_EXTENSIONS = {
  ".md",
  ".txt",
  ".py",
  ".yaml",
  ".yml",
  ".json",
  ".jsonl",
  ".csv",
  ".tex",
  ".ini",
  ".toml",
  ".cfg",
  ".gitignore",
}

TEXT_FILENAMES = {
  "Dockerfile",
  ".dockerignore",
}

SKIP_DIRS = {".git", ".venv", "node_modules", "__pycache__", "dist", "build"}
SKIP_FILES = {"anonymization_report.txt", "check_anonymization.py"}

PATTERNS = {
  "email": re.compile(r"[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}", re.IGNORECASE),
  "api_key": re.compile(r"(sk-[A-Za-z0-9_-]{16,}|sk-proj-[A-Za-z0-9_-]{16,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16})"),
  "internal_url": re.compile(r"https?://(?:localhost|127\.0\.0\.1|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(?:1[6-9]|2\d|3[0-1])\.\d+\.\d+)", re.IGNORECASE),
  "absolute_path_unix": re.compile(r"(?<![A-Za-z0-9_])/(?:Users|home|mnt|Volumes)/[^\s\"']+"),
  "absolute_path_windows": re.compile(r"[A-Za-z]:\\\\[^\s\"']+"),
  "raw_dataset_filename": re.compile(r"(Exigo_GA_joined\.csv|Dataset/weekly/|Dataset/)", re.IGNORECASE),
  "dotenv_reference": re.compile(r"(^|[^A-Za-z0-9_])\.env([A-Za-z0-9_.-]*)?", re.IGNORECASE),
}

BANNED_TOKENS = {
  "company_name": ["Colorstreet", "Exigo"],
  "author_name": ["JaeKyeong", "Jae Kyeong", "JaeKyeong-Kim", "jaekyeongkim", "jkkimds64", "donga.ac.kr"],
  "github_username": ["JaeKyeong-Kim", "jaekyeongkim"],
}


def _iter_text_files(root: Path):
  for path in root.rglob("*"):
    if not path.is_file():
      continue
    if any(part in SKIP_DIRS for part in path.parts):
      continue
    if path.name in SKIP_FILES:
      continue
    if path.suffix.lower() not in TEXT_EXTENSIONS and path.name not in TEXT_EXTENSIONS and path.name not in TEXT_FILENAMES:
      continue
    yield path


def _scan_file(path: Path) -> list[str]:
  try:
    text = path.read_text(encoding="utf-8")
  except UnicodeDecodeError:
    return []

  findings: list[str] = []
  rel_path = str(path.relative_to(ROOT))

  for label, pattern in PATTERNS.items():
    for match in pattern.finditer(text):
      snippet = match.group(0).strip().replace("\n", " ")
      findings.append(f"{rel_path}: {label}: {snippet[:120]}")

  lowered = text.lower()
  for label, tokens in BANNED_TOKENS.items():
    for token in tokens:
      if token.lower() in lowered:
        findings.append(f"{rel_path}: {label}: {token}")

  for match in re.finditer(r"github\.com/([A-Za-z0-9-]+)", text, re.IGNORECASE):
    findings.append(f"{rel_path}: github_url: {match.group(0)}")

  return findings


def main() -> None:
  parser = argparse.ArgumentParser(description="Scan the release package for possible de-anonymization leaks.")
  parser.add_argument("--root", type=str, default=".")
  parser.add_argument("--output", type=str, default="anonymization_report.txt")
  args = parser.parse_args()

  root = (ROOT / args.root).resolve()
  findings: list[str] = []
  scanned_files = 0
  for path in _iter_text_files(root):
    scanned_files += 1
    findings.extend(_scan_file(path))

  lines = [
    "Anonymous Release Validation Report",
    "root: .",
    f"scanned_text_files: {scanned_files}",
    f"warning_count: {len(findings)}",
    "",
  ]
  if findings:
    lines.append("Warnings:")
    lines.extend(f"- {finding}" for finding in findings)
  else:
    lines.append("Warnings:")
    lines.append("- none")

  output_path = ROOT / args.output
  output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
  print(output_path.relative_to(ROOT))


if __name__ == "__main__":
  main()
