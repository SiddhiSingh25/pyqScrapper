import json
import re
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

from config import BASE_URL, PYQ_TITLE


def normalize(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip()).lower()


def extract_branches(session, course_slug: str):
    url = f"{BASE_URL}/{course_slug}"
    response = session.get(url, timeout=(15, 45))
    response.raise_for_status()

    soup = BeautifulSoup(response.text, "html.parser")
    branches = {}
    pattern = re.compile(rf"^/{re.escape(course_slug)}/([^/?#]+)$")

    for anchor in soup.find_all("a", href=True):
        path = urlparse(anchor["href"]).path.rstrip("/")
        match = pattern.fullmatch(path)

        if not match:
            continue

        slug = match.group(1)

        # Prefer the branch card's main heading.
        heading = anchor.find(["h1", "h2", "h3", "h4"])

        if heading:
            name = heading.get_text(" ", strip=True)
        else:
            # Fallback: use the first non-empty text node only,
            # rather than all text inside the anchor.
            text_node = anchor.find(string=True, strip=True)
            name = text_node.strip() if text_node else ""

        if not name:
            name = slug

        branches[slug] = {
            "slug": slug,
            "name": name,
            "url": urljoin(BASE_URL, f"/{course_slug}/{slug}"),
        }

    return list(branches.values())

def extract_subjects(
    session,
    course_slug: str,
    branch_slug: str,
) -> list[dict]:
    """
    Extract all subjects for a branch, including their subject codes.

    Example:
        course_slug = "btech"
        branch_slug = "cse"
    """

    branch_url = f"{BASE_URL}/{course_slug}/{branch_slug}"

    response = session.get(
        branch_url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/130.0.0.0 Safari/537.36"
            ),
            "Accept": "text/html,application/xhtml+xml",
        },
        timeout=(15, 45),
    )
    response.raise_for_status()

    branch_payload = response.text

    # Find semester pages such as:
    # /btech/cse/6
    semester_pattern = (
        rf"/{re.escape(course_slug)}/"
        rf"{re.escape(branch_slug)}/(\d+)"
    )

    semester_numbers = sorted(
        {
            int(match)
            for match in re.findall(
                semester_pattern,
                branch_payload,
                flags=re.IGNORECASE,
            )
        }
    )

    subjects = []

    for semester in semester_numbers:
        semester_url = (
            f"{BASE_URL}/{course_slug}/"
            f"{branch_slug}/{semester}"
        )

        semester_response = session.get(
            semester_url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/130.0.0.0 Safari/537.36"
                ),
                "Accept": "text/html,application/xhtml+xml",
            },
            timeout=(15, 45),
        )
        semester_response.raise_for_status()

        semester_payload = semester_response.text

        # Find subject pages such as:
        # /btech/cse/6/software-engineering
        subject_pattern = (
            rf"/{re.escape(course_slug)}/"
            rf"{re.escape(branch_slug)}/"
            rf"{semester}/"
            rf"([a-z0-9]+(?:-[a-z0-9]+)*)"
        )

        subject_slugs = []

        for slug in re.findall(
            subject_pattern,
            semester_payload,
            flags=re.IGNORECASE,
        ):
            if slug not in subject_slugs:
                subject_slugs.append(slug)

        for slug in subject_slugs:

            if "lab" in slug.lower():
               continue

            subject_url = (
             f"{BASE_URL}/{course_slug}/"
             f"{branch_slug}/{semester}/{slug}")
            
            subject_url = (
                f"{BASE_URL}/{course_slug}/"
                f"{branch_slug}/{semester}/{slug}"
            )

            subject_response = session.get(
                subject_url,
                headers={
                    "User-Agent": (
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/130.0.0.0 Safari/537.36"
                    ),
                    "Accept": "text/html,application/xhtml+xml",
                },
                timeout=(15, 45),
            )
            subject_response.raise_for_status()

            subject_payload = subject_response.text

            # Extract AKTU subject code, e.g. BCS052
            subject_code_pattern = re.compile(
                r"\b([A-Z]{2,4}\d{3})\b",
                flags=re.IGNORECASE,
            )

            code_match = subject_code_pattern.search(subject_payload)
            subject_code = (
                code_match.group(1).upper()
                if code_match
                else None
            )
            

            subjects.append(
                {
                    "course": course_slug,
                    "branch": branch_slug,
                    "semester": semester,
                    "slug": slug,
                    "subject_code": subject_code,
                    "url": subject_url,
                }
            )

    return subjects







def _find_json_object_before(payload: str, title: str):
    title_index = payload.find(title)

    if title_index == -1:
        return None

    depth = 0
    open_index = None

    for index in range(title_index, -1, -1):
        char = payload[index]

        if char == "}":
            depth += 1
        elif char == "{":
            if depth == 0:
                open_index = index
                break
            depth -= 1

    if open_index is None:
        return None

    try:
        obj, _ = json.JSONDecoder().raw_decode(payload[open_index:])
        return obj
    except json.JSONDecodeError:
        return None


def _find_ids(obj):
    resource_ids = []

    if isinstance(obj, dict):
        for key in ("id", "resourceId", "resource_id"):
            resource_id = obj.get(key)
            if resource_id and resource_id not in resource_ids:
                resource_ids.append(resource_id)

        for value in obj.values():
            for resource_id in _find_ids(value):
                if resource_id not in resource_ids:
                    resource_ids.append(resource_id)

    elif isinstance(obj, list):
        for value in obj:
            for resource_id in _find_ids(value):
                if resource_id not in resource_ids:
                    resource_ids.append(resource_id)

    return resource_ids


def extract_pyq_resource_ids(session, subject_url: str):
    headers = {"RSC": "1", "Accept": "*/*"}
    print(f"        Requesting PYQ page: {subject_url}", flush=True)
    response = session.get(subject_url, headers=headers, timeout=(15, 30))
    response.raise_for_status()
    print("        PYQ page received; parsing resource IDs", flush=True)

    payload = response.text
    direct = _find_json_object_before(payload, PYQ_TITLE)
    resource_ids = _find_ids(direct)
    if resource_ids:
        return resource_ids

    fallback_pattern = (
        r'\{[^{}]*"title"\s*:\s*"'
        r'[^"]*Complete Last 10 Year PYQ[^"]*"[^{}]*\}'
    )

    for match in re.findall(fallback_pattern, payload):
        try:
            obj = json.loads(match)
        except json.JSONDecodeError:
            continue

        for resource_id in _find_ids(obj):
            if resource_id not in resource_ids:
                resource_ids.append(resource_id)

    return resource_ids
