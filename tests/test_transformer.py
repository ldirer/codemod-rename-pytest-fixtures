import libcst
import pytest
from libcst import matchers

from template.transformer import SQLAlchemyV2SyntaxTransformer
from template.transformer import args_with_db_matcher
from template.transformer import legacy_result_matcher
from template.transformer import legacy_result_matchers
from template.transformer import session_call_matcher
from .collector import FileTestCase
from .collector import collect_test_cases


@pytest.mark.parametrize("test_case", collect_test_cases())
def test_sqlalchemy_query_integration(test_case: FileTestCase) -> None:
    source_tree = libcst.parse_module(test_case.before)
    # print(source_tree)
    visited_tree = source_tree.visit(SQLAlchemyV2SyntaxTransformer())
    assert visited_tree.code == test_case.after


@pytest.mark.parametrize(
    "before, after",
    [
        pytest.param(
            "db.query(self.model).offset(skip).limit(limit).all()",
            "db.scalars(select(self.model).offset(skip).limit(limit)).all()",
            id="simple_query",
        ),
        pytest.param(
            'session.query(User).filter_by(name="some user").limit(1).first()',
            'session.scalars(select(User).filter_by(name="some user").limit(1)).first()',
            id="first_existing_limit",
        ),
        pytest.param(
            'session.query(User).filter_by(name="some user").order_by(User.id).first()',
            'session.scalars(select(User).filter_by(name="some user").order_by(User.id).limit(1)).first()',
            id="first_without_limit",
        ),
        pytest.param(
            "db.query(self.model).filter(self.model.account_id == account_id).filter(*filter_params)"
            ".order_by(*sort_params).offset(skip).limit(limit).all()",
            "db.scalars(select(self.model).where(self.model.account_id == account_id).where(*filter_params)"
            ".order_by(*sort_params).offset(skip).limit(limit)).all()",
            id="multiple_filters",
        ),
        pytest.param(
            "DBSession.query(TaskRun).get(task_run_id)",
            "DBSession.execute(select(TaskRun).where(TaskRun.id == task_run_id)).scalar_one_or_none()",
            id="legacy_get",
        ),
        pytest.param(
            "DBSession.query(TaskRun).get('1')",
            "DBSession.execute(select(TaskRun).where(TaskRun.id == '1')).scalar_one_or_none()",
            id="legacy_get_2",
        ),
        pytest.param(
            "user: User = DBSession.query(User).get(user_id)",
            "user: User = DBSession.execute(select(User).where(User.id == user_id)).scalar_one_or_none()",
            id="legacy_get_3",
        ),
        pytest.param(
            'db.query(User).filter_by(id="1").delete()', 'db.execute(delete(User).filter_by(id="1"))', id="delete"
        ),
        pytest.param(
            'db.query(User).filter_by(id="1").delete(synchronize_session=False)',
            'db.execute(delete(User).filter_by(id="1").execution_options(synchronize_session=False))',
            id="delete_with_options",
        ),
        pytest.param("client.delete(url)", "client.delete(url)", id="delete_false_positive"),
        pytest.param("db.query(User).count()", "db.execute(select(func.count(User.id))).scalar_one()", id="count"),
        pytest.param(
            "Application.query_preload().get(id)",
            "DBSession.execute(Application.query_preload().where(Application.id == id)).scalar_one_or_none()",
            id="query_preload",
        ),
        pytest.param(
            "Application.query_preload().filter_by(more=2).get(id)",
            "DBSession.execute(Application.query_preload().filter_by(more=2)"
            ".where(Application.id == id)).scalar_one_or_none()",
            id="query_preload_2",
        ),
        # unchanged
        pytest.param(
            should_be_ignored := "v.query(application_id=application_id)",
            should_be_ignored,
            id="should_be_ignored",
        ),
        pytest.param(
            "some_object.get('1')",
            "some_object.get('1')",
            id="get_to_ignore",
        ),
        pytest.param(
            already_new_style := 'session.execute(select(User).filter_by(name="some user")).scalars().all()',
            already_new_style,
            id="already_new_style_1",
        ),
        pytest.param(
            already_new_style := "db.execute(select(User)).all()",
            already_new_style,
            id="already_new_style_2",
        ),
        pytest.param(
            count_new_style := "db.execute(select(func.count(User.id))).scalar_one()",
            count_new_style,
            id="count_already_new_style",
        ),
    ],
)
def test_sqlalchemy_converter(monkeypatch, before, after):
    """
    https://docs.sqlalchemy.org/en/20/changelog/migration_20.html
    """

    # remove the part of the transformer that adds imports so the test is more targeted
    def noop(self, node, updated_node):
        # don't return node here, that would undo all our work !...
        return updated_node

    monkeypatch.setattr(SQLAlchemyV2SyntaxTransformer, "leave_Module", noop)

    source_tree = libcst.parse_module(before)
    visited_tree = source_tree.visit(SQLAlchemyV2SyntaxTransformer())
    assert visited_tree.code == after


def test_matcher_simplest_case():
    parsed = libcst.parse_expression("DBSession.query(Person).filter(Person.id=='PE1000').one()")
    print(parsed)
    # assert matchers.matches(parsed, client_call_matcher)


def test_session_matcher():
    # only `.query(model)` alone matches
    # parsed = libcst.parse_expression("db.query(self.model).offset(skip).limit(limit).all()")
    parsed = libcst.parse_expression("db.query(self.model)")
    print(parsed)
    assert matchers.matches(parsed, session_call_matcher)


#
#
# def test_matcher_desired_case():
#     from textwrap import dedent
#
#     parsed = libcst.parse_module(
#         dedent(
#             """
#     url = client.app.url_path_for(get_application.__name__, application_id=application.id)
#     assert url == f"{settings.API_V1_STR}/applications/{application.id}"
#     response = client.put(url, json={})"""
#         )
#     )
#     print(parsed)
#     # assert matchers.matches(parsed, client_call_matcher)

# https://docs.sqlalchemy.org/en/20/changelog/migration_20.html


@pytest.mark.parametrize(
    "legacy_code, expected_match",
    [
        ("DBSession.query(Person).filter(Person.id=='PE1000').one()", True),
        ("DBSession.query(Person).filter(Person.id=='PE1000').all()", True),
        ('DBSession.query(User).filter_by(name="some user").first()', True),
        ("db.query(self.model).offset(skip).limit(limit).all()", True),
        ('session.execute(select(User).filter_by(name="some user")).scalars().all()', False),
    ],
)
def test_legacy_result_matcher(legacy_code, expected_match):
    parsed = libcst.parse_expression(legacy_code)
    print(parsed)
    assert matchers.matches(parsed, legacy_result_matcher) is expected_match


@pytest.mark.parametrize(
    "legacy_code, expected_match",
    [("Application.query_preload().get(p.application_id)  # type: ignore[assignment]", True)],
)
def test_legacy_get_matcher(legacy_code, expected_match):
    parsed = libcst.parse_expression(legacy_code)
    assert matchers.matches(parsed, legacy_result_matchers["get"]) is expected_match


@pytest.mark.parametrize(
    "legacy_code, expected_match",
    [
        (
            """def my_func(db, other):
            pass
    """,
            True,
        ),
    ],
)
def test_args_with_db_matcher(legacy_code, expected_match):
    parsed = libcst.parse_module(legacy_code)
    function_node = parsed.body[0]
    assert matchers.matches(function_node.params, args_with_db_matcher) is expected_match


def test_helper():
    parsed = libcst.parse_module("""assert something == 'other'""")
    print(parsed.body[0])
