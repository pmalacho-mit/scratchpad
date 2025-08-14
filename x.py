from ast import Not
from re import L
from annotated_types import T
from sqlalchemy import ColumnElement
from sqlmodel import over, select
from pydantic import BaseModel

from common import (
    ID,
    TWithID,
    TWithIDAndTablename,
    WithID,
    tablename,
    ForeignKeyField,
    underscore,
    WithTableName,
)

from typing import (
    Any,
    Dict,
    TYPE_CHECKING,
    Final,
    Generic,
    Literal,
    Mapping,
    NotRequired,
    Self,
    Sequence,
    TypeVar,
    Protocol,
    Tuple,
    Type,
    TypeVarTuple,
    TypedDict,
    Union,
    cast,
    overload,
)

AllColumnNames = Literal["a_id", "b_id", "a_id_", "b_id_", "c_id"]

TRequiredColumns = TypeVar("TRequiredColumns", bound=AllColumnNames, contravariant=True)
TOptionalColumns = TypeVar("TOptionalColumns", bound=AllColumnNames, contravariant=True)

TIsNullable = TypeVar("TIsNullable", bound=bool)


class ColumnConstraint(TypedDict):
    index: NotRequired[bool]
    description: NotRequired[str]
    ondelete: NotRequired[Literal["CASCADE", "SET NULL", "RESTRICT"]]


class _WithID(WithID):
    @classmethod
    def Constraint(
        cls,
        *,
        nullable: TIsNullable = False,
        index=True,
        description: str | None = None,
        ondelete: Literal["CASCADE", "SET NULL", "RESTRICT"] | None = "CASCADE",
    ) -> ColumnConstraint[Self, TIsNullable]:
        return ColumnConstraint(
            model=cls,
            nullable=nullable,
            index=index,
            description=description,
            ondelete=ondelete,
        )


class WithForeignKeys:
    class Interface(Generic[TRequiredColumns, TOptionalColumns, TWithIDAndTablename]):
        @overload
        def __getattr__(self, name: TOptionalColumns) -> ID | None: ...
        @overload
        def __getattr__(self, name: TRequiredColumns) -> ID: ...
        def __getattr__(self, name: str) -> ID | None: ...

        @classmethod
        def Join(
            cls, model: type[TWithIDAndTablename]
        ) -> Tuple[type[TWithIDAndTablename], ColumnElement[bool]]: ...

    class Config(BaseModel):
        nullable: bool = False
        index: bool = True
        description: str | None = None
        ondelete: Literal["CASCADE", "SET NULL", "RESTRICT"] | None = "CASCADE"

        def to_field(self, model: Type[TWithIDAndTablename]):
            return ForeignKeyField(
                table=model,
                nullable=self.nullable,
                index=self.index,
                description=self.description,
                ondelete=self.ondelete,
            )

    class _Config(TypedDict):
        nullable: NotRequired[bool]
        index: NotRequired[bool]
        description: NotRequired[str]
        ondelete: NotRequired[Literal["CASCADE", "SET NULL", "RESTRICT"]]


DefaultConfig = Literal["index", "cascade on delete"]
AllConfig = Union[
    DefaultConfig, Literal["no index", "set null on delete", "restrict on delete"]
]

type ForeignKeyModel = Union[WithTableName, WithID]

type RequiredForeignKey[Name: str, Model: ForeignKeyModel] = Tuple[
    Name, Type[Model], *Tuple[AllConfig, ...]
]

type RequiredForeignKeyWithDescription[Name: str, Model: ForeignKeyModel] = Tuple[
    Name, str, Type[Model], *Tuple[AllConfig, ...]
]

type OptionalForeignKey[Name: str, Model: ForeignKeyModel] = Tuple[
    Name, Type[Model], Literal["nullable"], *Tuple[AllConfig, ...]
]


def foreignkeys(
    *mapping: (
        RequiredForeignKey[TRequiredColumns, TWithIDAndTablename]
        | RequiredForeignKeyWithDescription[TRequiredColumns, TWithIDAndTablename]
        | Tuple[TOptionalColumns, Type[TWithIDAndTablename], Literal["nullable"]]
        | Tuple[
            TOptionalColumns,
            Type[TWithIDAndTablename],
            Literal["nullable"],
            *Tuple[AllConfig, ...],
        ]
    ),
    # mapping: Mapping[TColumnName, Type[TWithIDAndTablename]],
    # *,
    # config: Mapping[Type[TWithIDAndTablename], WithForeignKeys.Config] | None = None,
) -> Type[
    WithForeignKeys.Interface[TRequiredColumns, TOptionalColumns, TWithIDAndTablename]
]:
    model_to_column = {model: column for column, model in mapping.items()}

    class Mixin:
        __annotations__ = {
            column: (config[model] or WithForeignKeys.Config()).to_field(model)
            for model, column in mapping.items()
        }
        locals().update({fk_attr: fk_field})

        @classmethod
        def Join(
            cls, model: Type[TWithIDAndTablename]
        ) -> Tuple[Type[TWithIDAndTablename], ColumnElement[bool]]:
            if model not in mapping:
                raise ValueError(f"No foreign key relationship with {model.__name__}")
            column = getattr(cls, model_to_column[model])
            withID: WithID = model  # type: ignore
            return (model, column == withID.id)

    return cast(
        Type[WithForeignKeys.Interface[TWithIDAndTablename, TRequiredColumns]], Mixin
    )


class A(_WithID, tablename("singular"), table=True):
    pass


class B(_WithID, tablename("singular"), table=True):
    pass


class C(_WithID, tablename("singular"), table=True):
    pass


x: WithForeignKeys._Config = {}


class Test(
    WithID,
    tablename("singular"),
    foreignkeys(
        ("a_id", A, "no index", "cascade on delete"),
        ("a_id_", "ee", A),
        ("b_id", B, "nullable", "index", "cascade on delete", "no index"),
        ("b_id_", B, "nullable", "index"),
        # ("c_id", C.Constraint()),
    ),
    table=True,
):
    pass


y = Test().id

a = Test().a_id
a_ = Test().a_id_

b = Test().b_id
b_ = Test().b_id_

select(Test).join(*Test.Join(A))
select(Test).join(*Test.Join(B))
