from .common import (
    WithID,
    tablename,
    id_as_foreign_key,
    ForeignKeyField,
    TWithIDAndTablename,
)

from sqlmodel import select

from typing import Mapping, Type


class A(WithID, tablename("singular"), table=True):
    pass


class B(WithID, tablename("singular"), table=True):
    pass


class C(WithID, tablename("singular"), table=True):
    pass


def withForeignKeyRelationships(
    relationships: Mapping[type[TWithIDAndTablename], str],
):
    pass


class TestClass(
    WithID,
    withForeignKeyRelationships({A: "a_id", B: "b_id"}),
    tablename("singular"),
    table=True,
):
    pass


select(A, B, TestClass).join(*TestClass.Join(A))

select(A, B, TestClass).join(*TestClass.Join(B))

# This should error, since TestClass does not have a relationship with C
select(A, B, TestClass).join(*TestClass.Join(C))
