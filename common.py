from sqlmodel import Field, SQLModel, TIMESTAMP, String, over, select
from sqlalchemy import ColumnElement
from sqlalchemy.orm import declared_attr


from typing import overload, Union, TypeVar, Literal, Mapping
from uuid import UUID, uuid4
from abc import ABC as IsAbstractClass
import re

ID = UUID

get_id = uuid4


def underscore(word: str) -> str:
    """
    Make an underscored, lowercase form from the expression in the string.

    Example::

        >>> underscore("DeviceType")
        'device_type'

    As a rule of thumb you can think of :func:`underscore` as the inverse of
    :func:`camelize`, though there are cases where that does not hold::

        >>> camelize(underscore("IOError"))
        'IoError'

    """
    word = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", word)
    word = re.sub(r"([a-z\d])([A-Z])", r"\1_\2", word)
    word = word.replace("-", "_")
    return word.lower()


class TableNameSanitizer:
    """A utility class for sanitizing table names for SQL databases."""

    non_alphanumeric_or_underscore = re.compile(r"[^a-zA-Z0-9_]")
    opening_letter_or_underscore = re.compile(r"^[a-zA-Z_]")
    combined = re.compile(r"^[a-zA-Z_][a-zA-Z0-9_]*$")

    @classmethod
    def Sanitize(
        cls, tablename: str, preserve_empty=False, automatically_truncate=True
    ) -> str:
        """
        Sanitizes a string to be a valid name for a SQL table.

        Args:
            tablename (str): The table name to be sanitized.
            preserve_empty (bool, optional): Whether to preserve an empty string as the table name. Defaults to False.
            automatically_truncate (bool, optional): Whether to automatically truncate the table name to 63 characters (max length for PostgreSQL). Defaults to True.

        Raises:
            ValueError: If the table name is invalid after sanitization.
        """
        if tablename == "" and preserve_empty:
            return tablename
        sanitized = re.sub(cls.non_alphanumeric_or_underscore, "_", tablename)
        if not re.match(cls.opening_letter_or_underscore, sanitized):
            sanitized = "_" + sanitized
        if automatically_truncate and len(sanitized) > 63:
            sanitized = sanitized[:63]
        if re.match(cls.combined, sanitized):
            return sanitized
        else:
            raise ValueError(
                f"Invalid table name after sanitization. {tablename} -> {sanitized}"
            )

    @classmethod
    def SnakeAndSanitize(cls, tablename: str) -> str:
        """Sanitizes a string to be a valid snake_case name for a SQL table."""
        return underscore(cls.Sanitize(tablename))


class WithID(SQLModel, IsAbstractClass):
    """A base class for models that have an ID (UUID, specifically)."""

    id: ID = Field(
        default_factory=get_id,
        primary_key=True,
        index=True,
        nullable=False,
        description="Unique identifier for the model (used as primary_key).",
    )
    """The unique identifier for the model (used as primary_key)."""


class WithTableName(SQLModel, IsAbstractClass):
    """A base class for models that specify their own tablename (instead of letting SQLModel do it automatically)."""

    __tablename_parts__: list[str | None] = []
    """The parts of the tablename. If a part is None, it will be replaced with the (lowercase and sanitized) class name."""

    @classmethod
    def SanitizeClassName(cls, name: str) -> str:
        """Sanitizes the given class name by converting it to snake case and removing any invalid characters."""
        return name  # TableNameSanitizer.SnakeAndSanitize(name)

    @classmethod
    def __Fill_In_Parts(cls) -> list[str]:
        parts = cls.__tablename_parts__
        name = cls.SanitizeClassName(cls.__name__)
        # hack for plural table names with class names ending in 'y'
        if len(parts) >= 2 and parts[0] is None and parts[1] == "s" and name[-1] == "y":
            name = name[:-1] + "ie"
        return (
            [part if part is not None else name for part in parts]
            if len(parts) > 0
            else [name]
        )

    @declared_attr  # type: ignore
    def __tablename__(cls) -> str:  # type: ignore
        """The name of the table in the database."""
        joined = "".join(cls.__Fill_In_Parts())
        if len(joined) > 63:
            raise ValueError(
                f"Computed table name '{joined}' is too long. The maximum length is 63 characters. Consider shortening your branch name."
            )
        return joined

    @classmethod
    def Get_Tablename(cls) -> str:
        return cls.__tablename__  # type: ignore


TWithID = TypeVar("TWithID", bound=WithID)
TWithTablename = TypeVar("TWithTablename", bound=WithTableName)
TWithIDAndTablename = TypeVar("TWithIDAndTablename", bound=Union[WithTableName, WithID])


def tablename_mixin(*parts: str | None) -> type[WithTableName]:
    """
    Creates a mixin class with a dynamically generated table name based on the provided parts.

    Args:
        *parts: Variable number of strings or None values representing the parts of the table name (joined together via the empty string).

    Returns:
        A dynamically generated mixin class with a table name derived from the provided parts.
    """
    class_name = f"{WithTableName.__name__}_{
        '_'.join([part for part in parts if part is not None])}"
    class_attrs = {
        "__tablename_parts__": [
            TableNameSanitizer.Sanitize(part, True) if part is not None else None
            for part in parts
        ]
    }
    return type(class_name, (WithTableName,), class_attrs)


@overload
def tablename(setting: Literal["singular"]) -> type[WithTableName]:
    """
    Names the corresponding table (i.e. `__tablename__` property) to be the plural form of the classname (as well as 'sanitized').
    """
    ...


@overload
def tablename(setting: Literal["plural"]) -> type[WithTableName]:
    """
    Names the corresponding table (i.e. `__tablename__` property) to be the plural form of the classname (as well as 'sanitized').
    """
    ...


@overload
def tablename(setting: Literal["uuid"]) -> type[WithTableName]:
    """
    Names the corresponding table (i.e. `__tablename__` property) to have a trailing UUID after the classname (as well as 'sanitized').
    """
    ...


@overload
def tablename(setting: Literal["custom"], name: str) -> type[WithTableName]:
    """
    Names the corresponding table (i.e. `__tablename__` property) to be a custom string (as well as 'sanitized').
    """
    ...


def tablename(
    setting: Union[
        Literal["plural"], Literal["uuid"], Literal["custom"], Literal["singular"]
    ],
    name: str | None = None,
) -> type[WithTableName]:
    if setting == "plural":
        # Can be made more sophisticated to better pluralize
        return tablename_mixin(None, "s")
    elif setting == "singular":
        return tablename_mixin(None)
    elif setting == "uuid":
        return tablename_mixin(None, str(uuid4()).replace("-", ""))
    elif setting == "custom":
        if name is None:
            raise ValueError("Custom table name requires a name to be provided.")
        return tablename_mixin(name)
    else:
        raise ValueError(f"Unknown setting: {setting}")


def get_tablename(table: type[TWithIDAndTablename]):
    withTableName: WithTableName = table  # type: ignore
    return withTableName.Get_Tablename()


def id_as_foreign_key(table: type[TWithIDAndTablename]):
    return f"{get_tablename(table)}.id"


def ForeignKeyField(
    table: type[TWithIDAndTablename],
    *,
    nullable: bool = False,
    index: bool = False,
    description: str | None = None,
    ondelete: Literal["CASCADE", "SET NULL", "RESTRICT"] | None = "CASCADE",
) -> ID:
    """Creates a foreign key field for the given table.

    Note: It is critical that consumers of this function explicitly type the property as `ID`
    to ensure correct typing and behavior with SQLModel/SQLAlchemy.
    """
    description = (
        description
        or f"The id of the associated {table.__name__} model (table: {get_tablename(table)})."
    )
    if ondelete is None:
        return Field(
            foreign_key=id_as_foreign_key(table),
            nullable=nullable,
            index=index,
            description=description,
        )
    elif ondelete == "SET NULL":
        if nullable:
            return Field(
                foreign_key=id_as_foreign_key(table),
                nullable=True,
                index=index,
                description=description,
                ondelete="SET NULL",
            )
        else:
            raise ValueError(
                f"Cannot set ondelete='SET NULL' for non-nullable foreign key to {table.__name__}."
            )
    else:
        return Field(
            foreign_key=id_as_foreign_key(table),
            nullable=nullable,
            index=index,
            description=description,
            ondelete=ondelete,
        )
