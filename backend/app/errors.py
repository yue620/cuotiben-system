import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

_DEFAULT_MESSAGES = {
    404: "资源不存在",
    405: "请求方法不允许",
}

# 字段名 -> 面向用户的中文名，用于拼接校验失败的提示
FIELD_LABELS = {
    "content": "题目内容",
    "name": "学科名称",
    "subject_id": "学科",
    "mistake_id": "错题编号",
    "page": "页码",
    "page_size": "每页数量",
    "q": "关键字",
    "mastery_min": "最低掌握程度",
    "mastery_max": "最高掌握程度",
    "level": "掌握程度",
    "difficulty": "难度",
    "tag": "标签",
    "ids": "错题编号列表",
    "mistake_ids": "错题编号",
    "title": "试卷标题",
    "class_name": "班级",
    "exam_date": "考试日期",
    "period": "统计周期",
    "start": "起始日期",
    "end": "结束日期",
}

_REQUIRED_TYPES = {"missing", "string_too_short", "too_short"}
_OUT_OF_RANGE_TYPES = {
    "greater_than_equal",
    "less_than_equal",
    "greater_than",
    "less_than",
    "too_long",
}


def _field_message(error_type: str) -> str:
    if error_type in _REQUIRED_TYPES:
        return "不能为空"
    if error_type in _OUT_OF_RANGE_TYPES:
        return "超出范围"
    return "格式不正确"


def envelope(code: int, message: str, data: object = None) -> dict:
    """统一响应结构：code 必须等于 HTTP 状态码。"""
    return {"code": code, "message": message, "data": data}


class AppError(Exception):
    """业务错误基类。子类的 code 固定等于对应的 HTTP 状态码。"""

    code = 500

    def __init__(self, message: str, data: object = None) -> None:
        super().__init__(message)
        self.message = message
        self.data = data


class BadRequestError(AppError):
    """请求本身不成立（如缺少上传文件），对应 400。"""

    code = 400


class ValidationFailed(AppError):
    """业务校验未通过（字段合法但取值不被接受，如引用了不存在的学科）。"""

    code = 422

    @classmethod
    def for_field(cls, field: str, reason: str, label: str) -> "ValidationFailed":
        """按"字段中文名 + 原因"拼出提示，并在 data 里回填出错的字段。"""
        return cls(f"{label}{reason}", {"fields": [{"field": field, "message": reason}]})


class NotFoundError(AppError):
    """请求的资源不存在，对应 404；data 可带未找到的编号明细。"""

    code = 404


class ConflictError(AppError):
    """与现有数据状态冲突（如未达四级就清理），对应 409；data 说明冲突原因。"""

    code = 409


class PayloadTooLargeError(AppError):
    """上传内容超过大小上限，对应 413。"""

    code = 413


class UnsupportedMediaTypeError(AppError):
    """上传的文件不是受支持的图片格式，对应 415。"""

    code = 415


def _field_name(error: dict) -> str:
    """取字段名：数组元素的 loc 末尾是下标（如 ["body","ids",0]），要跳过数字。"""
    for part in reversed(error["loc"]):
        if isinstance(part, str):
            return part
    return str(error["loc"][-1])


def register_exception_handlers(app: FastAPI) -> None:
    """注册全局异常处理器：把业务错误、HTTP 错误、参数校验错误都转成统一信封。

    未预期的异常只写日志，对外统一返回 500 文案，绝不泄露堆栈。
    """

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        """把业务异常按自身 code/message/data 序列化成统一信封。"""
        return JSONResponse(status_code=exc.code, content=envelope(exc.code, exc.message, exc.data))

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        """把框架抛出的 HTTPException 换成中文默认文案，仍保留原状态码。"""
        message = _DEFAULT_MESSAGES.get(exc.status_code, str(exc.detail))
        return JSONResponse(status_code=exc.status_code, content=envelope(exc.status_code, message))

    @app.exception_handler(RequestValidationError)
    async def handle_validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        """把 Pydantic 校验错误整理成中文字段列表；JSON 解析失败单独当作 400。"""
        if any(err["type"] == "json_invalid" for err in exc.errors()):
            return JSONResponse(status_code=400, content=envelope(400, "请求格式不正确"))
        fields = [
            {"field": _field_name(err), "message": _field_message(err["type"])}
            for err in exc.errors()
        ]
        first = fields[0]
        label = FIELD_LABELS.get(first["field"], first["field"])
        return JSONResponse(
            status_code=422,
            content=envelope(422, f"{label}{first['message']}", {"fields": fields}),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
        """兜底未预期异常：堆栈只写日志，对外固定返回 500 文案。"""
        # 堆栈只写日志，不返回给客户端
        logger.exception("unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(status_code=500, content=envelope(500, "服务器开小差了，请稍后再试"))
