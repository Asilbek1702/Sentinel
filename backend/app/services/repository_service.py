
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.repository import Repository
from app.schemas.repository import RepositoryCreate, RepositoryUpdate


UNIQUE_FULL_NAME_CONSTRAINTS = {
    "uq_repositories_user_full_name",
}


def is_duplicate_full_name_error(error: IntegrityError) -> bool:
    original_error = error.orig

    sqlstate = (
        getattr(original_error, "sqlstate", None)
        or getattr(original_error, "pgcode", None)
    )

    diagnostic = getattr(original_error, "diag", None)
    constraint_name = getattr(diagnostic, "constraint_name", None)

    return (
        sqlstate == "23505"
        and constraint_name in UNIQUE_FULL_NAME_CONSTRAINTS
    )


def handle_integrity_error(error: IntegrityError) -> None:
    if is_duplicate_full_name_error(error):
        raise ValueError(
            "Repository with this full_name already exists for this user"
        ) from error

    raise error


def get_repositories(
    db: Session,
    user_id: int,
    search: str | None = None,
    language: str | None = None,
    skip: int = 0,
    limit: int = 100,
):
    query = select(Repository).where(
        Repository.user_id == user_id
    )

    if search:
        search_term = f"%{search}%"

        query = query.where(
            Repository.name.ilike(search_term)
            | Repository.full_name.ilike(search_term)
        )

    if language:
        query = query.where(
            Repository.language.ilike(language)
        )

    query = (
        query
        .order_by(Repository.created_at.desc())
        .offset(skip)
        .limit(limit)
    )

    return db.scalars(query).all()


def get_repository(
    db: Session,
    repository_id: int,
    user_id: int,
):
    query = select(Repository).where(
        Repository.id == repository_id,
        Repository.user_id == user_id,
    )

    return db.scalar(query)


def create_repository(
    db: Session,
    data: RepositoryCreate,
    user_id: int,
):
    repository_data = data.model_dump()

    if repository_data["url"] is not None:
        repository_data["url"] = str(repository_data["url"])

    repository = Repository(
        **repository_data,
        user_id=user_id,
    )

    try:
        db.add(repository)
        db.commit()
        db.refresh(repository)

        return repository

    except IntegrityError as error:
        db.rollback()
        handle_integrity_error(error)


def update_repository(
    db: Session,
    repository: Repository,
    data: RepositoryUpdate,
):
    update_data = data.model_dump(exclude_unset=True)

    if "url" in update_data and update_data["url"] is not None:
        update_data["url"] = str(update_data["url"])

    for field, value in update_data.items():
        setattr(repository, field, value)

    try:
        db.commit()
        db.refresh(repository)

        return repository

    except IntegrityError as error:
        db.rollback()
        handle_integrity_error(error)


def delete_repository(db: Session, repository: Repository):
    try:
        db.delete(repository)
        db.commit()

    except Exception:
        db.rollback()
        raise
