import threading
from concurrent.futures import (
    ALL_COMPLETED,
    FIRST_COMPLETED,
    ThreadPoolExecutor,
    wait,
)

from config import COURSES, DOWNLOAD_WORKERS
from db import PyqDatabase
from downloader import download_and_store_pyq
from http_client import create_session
from parsers import (
    extract_branches,
    extract_pyq_resource_ids,
    extract_subjects,
)


def title_from_slug(slug: str) -> str:
    return slug.replace("-", " ").title()


def _persist_completed_downloads(pending, database, wait_for_first=False):
    while pending:
        return_when = FIRST_COMPLETED if wait_for_first else ALL_COMPLETED
        completed, _ = wait(pending, timeout=30, return_when=return_when)

        if not completed:
            resource_ids = ", ".join(
                str(task["resource_id"]) for task in pending.values()
            )
            print(
                f"      Still processing {len(pending)} resource(s); "
                f"none finished in 30 seconds: {resource_ids}",
                flush=True,
            )
            continue

        for future in completed:
            task = pending.pop(future)

            try:
                stored = future.result()

                if (
                    not stored
                    or stored.get("skipped")
                    or not (stored.get("files") or stored.get("cloudinary"))
                ):
                    print(
                        f"      Not saved to database: {task['resource_id']} "
                        f"(no recent-year PDF)",
                        flush=True,
                    )
                    continue

            except Exception as error:
                print(
                    f"      Download/upload failed for "
                    f"{task['resource_id']}: {error}",
                    flush=True,
                )
                continue

            files = stored.get("files") or [stored]
            for file_entry in files:
                url = (file_entry.get("cloudinary") or {}).get("url")
                file_asset_id = database.upsert_file_asset(url)
                if not file_asset_id:
                    print(
                        f"      Not saved to database: {task['resource_id']} "
                        f"(missing Cloudinary URL)",
                        flush=True,
                    )
                    continue

                database.upsert_question_paper(
                    curriculum_id=task["curriculum_id"],
                    file_asset_id=file_asset_id,
                )

                print(
                    f"      Saved: {task['subject_slug']} "
                    f"({task['resource_id']}) -> {file_entry['localPdfPath']}",
                    flush=True,
                )

        if wait_for_first:
            return


def main():
    session = create_session()
    database = PyqDatabase()
    worker_local = threading.local()
    worker_sessions = []
    worker_sessions_lock = threading.Lock()

    def download_task(task):
        worker_session = getattr(worker_local, "session", None)
        if worker_session is None:
            worker_session = create_session()
            worker_local.session = worker_session
            with worker_sessions_lock:
                worker_sessions.append(worker_session)

        return download_and_store_pyq(
            session=worker_session,
            resource_id=task["resource_id"],
            course_slug=task["course_slug"],
            branch_slug=task["branch_slug"],
            semester=task["semester"],
            subject_slug=task["subject_slug"],
        )

    try:
        with ThreadPoolExecutor(max_workers=DOWNLOAD_WORKERS) as executor:
            print(
                f"Using {DOWNLOAD_WORKERS} download/upload workers",
                flush=True,
            )
            pending = {}
            max_pending = DOWNLOAD_WORKERS * 2

            for course in COURSES:
                course_id = database.upsert_course(course)
                print(f"\nCourse: {course['name']} ({course['slug']})")

                branches = extract_branches(session, course["slug"])
                print(f"Branches found: {len(branches)}")

                for branch in branches:
                    branch_id = database.upsert_branch(course_id, branch)
                    print(f"  Branch: {branch['name']} ({branch['slug']})")

                    subjects = extract_subjects(
                        session,
                        course["slug"],
                        branch["slug"],
                    )

                    print(f"    Subjects found: {len(subjects)}")

                    for subject in subjects:
                        subject_name = title_from_slug(subject["slug"])
                        subject_code = subject.get("subject_code")

                        subject_id = database.upsert_subject(
                            {
                                "slug": subject["slug"],
                                "name": subject_name,
                            }
                        )

                        curriculum_id = database.upsert_curriculum(
                            course_id=course_id,
                            branch_id=branch_id,
                            subject_id=subject_id,
                            subject_code=subject_code,
                        )

                        print(
                            f"      Looking up PYQ: {subject['slug']} "
                            f"(semester {subject['semester']})",
                            flush=True,
                        )

                        try:
                            resource_ids = extract_pyq_resource_ids(
                                session,
                                subject["url"],
                            )
                        except Exception as error:
                            print(f"      PYQ lookup failed: {error}")
                            continue

                        print(
                            f"      PYQ lookup complete: "
                            f"{len(resource_ids)} resource(s)",
                            flush=True,
                        )

                        if not resource_ids:
                            print(
                                f"      No PYQ: {subject['slug']} "
                                f"(semester {subject['semester']})"
                            )
                            continue

                        for resource_id in resource_ids:
                            task = {
                                "curriculum_id": curriculum_id,
                                "semester": subject["semester"],
                                "resource_id": resource_id,
                                "course_slug": course["slug"],
                                "branch_slug": branch["slug"],
                                "subject_slug": subject["slug"],
                            }
                            future = executor.submit(download_task, task)
                            pending[future] = task

                            if len(pending) >= max_pending:
                                print(
                                    f"      Download queue full "
                                    f"({len(pending)} pending); waiting "
                                    f"for one to finish",
                                    flush=True,
                                )
                                _persist_completed_downloads(
                                    pending,
                                    database,
                                    wait_for_first=True,
                                )

            _persist_completed_downloads(pending, database)

    finally:
        for worker_session in worker_sessions:
            worker_session.close()
        database.close()
        session.close()


if __name__ == "__main__":
    main()
