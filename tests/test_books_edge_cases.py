from datetime import date
import pytest
from fastapi.testclient import TestClient
from app.models import Book


class TestCreateBookEdgeCases:
    """测试创建书籍的边界情况"""

    def test_create_book_missing_title(self, client: TestClient):
        """测试创建书籍时缺少title参数"""
        response = client.post("/books", params={"pages": 100})
        assert response.status_code == 422
        error_detail = response.json()["detail"]
        assert any(error["loc"][-1] == "title" for error in error_detail)

    def test_create_book_missing_pages(self, client: TestClient):
        """测试创建书籍时缺少pages参数"""
        response = client.post("/books", params={"title": "Test Book"})
        assert response.status_code == 422
        error_detail = response.json()["detail"]
        assert any(error["loc"][-1] == "pages" for error in error_detail)

    def test_create_book_missing_both_fields(self, client: TestClient):
        """测试创建书籍时缺少所有必需参数"""
        response = client.post("/books")
        assert response.status_code == 422
        error_detail = response.json()["detail"]
        missing_fields = [error["loc"][-1] for error in error_detail]
        assert "title" in missing_fields
        assert "pages" in missing_fields

    def test_create_book_invalid_pages_type(self, client: TestClient):
        """测试创建书籍时pages参数类型错误"""
        response = client.post("/books", params={"title": "Test Book", "pages": "not-a-number"})
        assert response.status_code == 422


class TestFindBookEdgeCases:
    """测试查询书籍的边界情况"""

    def test_find_book_nonexistent_id(self, client: TestClient):
        """测试查询不存在的书籍ID"""
        response = client.get("/books/9999")
        assert response.status_code == 404
        assert response.json()["detail"] == "Book not found"

    def test_find_book_negative_id(self, client: TestClient):
        """测试查询负数ID"""
        response = client.get("/books/-1")
        assert response.status_code == 404

    def test_find_book_zero_id(self, client: TestClient):
        """测试查询ID为0"""
        response = client.get("/books/0")
        assert response.status_code == 404


class TestUpdateBookEdgeCases:
    """测试更新书籍的边界情况"""

    def test_update_book_nonexistent_id(self, client: TestClient):
        """测试更新不存在的书籍"""
        response = client.put("/books", params={
            "id": 9999,
            "title": "Updated Title"
        })
        assert response.status_code == 404
        assert response.json()["detail"] == "Book not found"

    def test_update_book_negative_id(self, client: TestClient):
        """测试更新负数ID的书籍"""
        response = client.put("/books", params={
            "id": -1,
            "title": "Updated Title"
        })
        assert response.status_code == 404

    def test_update_book_without_changes(self, client: TestClient, db_session):
        """测试更新书籍但不提供任何修改字段"""
        book = Book(title="Original Title", pages=100, created_at=date.today())
        db_session.add(book)
        db_session.commit()
        db_session.refresh(book)

        response = client.put("/books", params={"id": book.id})
        assert response.status_code == 200
        assert response.json()["message"] == "success"


class TestDeleteBookEdgeCases:
    """测试删除书籍的边界情况"""

    def test_delete_book_nonexistent_id(self, client: TestClient):
        """测试删除不存在的书籍"""
        response = client.delete("/books", params={"id": 9999})
        assert response.status_code == 404
        assert response.json()["detail"] == "Book not found"

    def test_delete_book_negative_id(self, client: TestClient):
        """测试删除负数ID的书籍"""
        response = client.delete("/books", params={"id": -1})
        assert response.status_code == 404

    def test_delete_and_find_nonexistent_after_delete(self, client: TestClient, db_session):
        """测试删除后再查询（确保返回404）"""
        book = Book(title="Test Book", pages=200, created_at=date.today())
        db_session.add(book)
        db_session.commit()
        db_session.refresh(book)
        book_id = book.id

        delete_response = client.delete("/books", params={"id": book_id})
        assert delete_response.status_code == 200
        assert delete_response.json()["message"] == "success"

        find_response = client.get(f"/books/{book_id}")
        assert find_response.status_code == 404
        assert find_response.json()["detail"] == "Book not found"


class TestFullFlowEdgeCases:
    """测试完整流程的边界情况"""

    def test_crud_full_flow(self, client: TestClient):
        """测试完整的CRUD流程"""
        create_response = client.post("/books", params={
            "title": "Test Book",
            "pages": 150
        })
        assert create_response.status_code == 200

        get_all_response = client.get("/books")
        assert get_all_response.status_code == 200
        books = get_all_response.json()["result"]["books"]
        assert len(books) == 1
        book_id = books[0]["id"]

        update_response = client.put("/books", params={
            "id": book_id,
            "title": "Updated Book"
        })
        assert update_response.status_code == 200

        get_response = client.get(f"/books/{book_id}")
        assert get_response.status_code == 200
        assert get_response.json()["result"]["book"]["title"] == "Updated Book"

        delete_response = client.delete("/books", params={"id": book_id})
        assert delete_response.status_code == 200

        get_after_delete_response = client.get(f"/books/{book_id}")
        assert get_after_delete_response.status_code == 404

    def test_update_deleted_book(self, client: TestClient, db_session):
        """测试更新已删除的书籍"""
        book = Book(title="Test Book", pages=100, created_at=date.today())
        db_session.add(book)
        db_session.commit()
        db_session.refresh(book)
        book_id = book.id

        client.delete("/books", params={"id": book_id})

        update_response = client.put("/books", params={
            "id": book_id,
            "title": "Should Fail"
        })
        assert update_response.status_code == 404

    def test_double_delete(self, client: TestClient, db_session):
        """测试重复删除同一本书"""
        book = Book(title="Test Book", pages=100, created_at=date.today())
        db_session.add(book)
        db_session.commit()
        db_session.refresh(book)
        book_id = book.id

        first_delete = client.delete("/books", params={"id": book_id})
        assert first_delete.status_code == 200

        second_delete = client.delete("/books", params={"id": book_id})
        assert second_delete.status_code == 404
