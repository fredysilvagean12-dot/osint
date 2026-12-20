"""Compatibilidad mínima con el paquete `onnx` respaldada por onnxruntime.

InsightFace usa `onnx` solo para leer metadatos de los modelos ONNX (entradas,
salidas y nombres de nodos). En Termux/Android no hay paquete `onnx` y
compilarlo desde fuente tarda más de una hora, así que este módulo expone la
misma API básica usando `onnxruntime`, que sí está disponible como paquete
nativo (`pkg install python-onnxruntime`).

Se registra en `sys.modules["onnx"]` solo si el paquete real no existe.
"""

from __future__ import annotations

import types
from typing import Any

import numpy as np
import onnxruntime as ort

# Tipo de tensor ONNX (TensorProto) -> dtype de NumPy.
_DTYPE_BY_ENUM: dict[int, Any] = {
    1: np.float32,
    2: np.uint8,
    3: np.int8,
    4: np.uint16,
    5: np.int16,
    6: np.int32,
    7: np.int64,
    8: np.str_,
    9: np.bool_,
    10: np.float16,
    11: np.float64,
    12: np.uint32,
    13: np.uint64,
    14: np.complex64,
    15: np.complex128,
}

# Cadena que devuelve onnxruntime ("tensor(float)") -> TensorProto.
_ENUM_BY_ORT_TYPE: dict[str, int] = {
    "tensor(float)": 1,
    "tensor(uint8)": 2,
    "tensor(int8)": 3,
    "tensor(uint16)": 4,
    "tensor(int16)": 5,
    "tensor(int32)": 6,
    "tensor(int64)": 7,
    "tensor(string)": 8,
    "tensor(bool)": 9,
    "tensor(float16)": 10,
    "tensor(double)": 11,
    "tensor(uint32)": 12,
    "tensor(uint64)": 13,
    "tensor(complex64)": 14,
    "tensor(complex128)": 15,
}


class _Dimension:
    __slots__ = ("dim_value", "dim_param")

    def __init__(self, value: Any) -> None:
        if isinstance(value, int):
            self.dim_value = value
            self.dim_param = ""
        elif isinstance(value, str):
            self.dim_value = 0
            self.dim_param = value
        else:
            self.dim_value = 0
            self.dim_param = ""


class _Shape:
    __slots__ = ("dim",)

    def __init__(self, shape: Any) -> None:
        self.dim = [_Dimension(value) for value in (shape or [])]


class _TensorType:
    __slots__ = ("elem_type", "shape")

    def __init__(self, elem_type: int, shape: Any) -> None:
        self.elem_type = elem_type
        self.shape = _Shape(shape)


class _ValueType:
    __slots__ = ("tensor_type",)

    def __init__(self, elem_type: int, shape: Any) -> None:
        self.tensor_type = _TensorType(elem_type, shape)


class _ValueInfo:
    __slots__ = ("name", "type")

    def __init__(self, name: str, elem_type: int, shape: Any) -> None:
        self.name = name
        self.type = _ValueType(elem_type, shape)


class _Graph:
    __slots__ = ("input", "output", "node")

    def __init__(self, inputs: list[_ValueInfo], outputs: list[_ValueInfo]) -> None:
        self.input = inputs
        self.output = outputs
        self.node: list[Any] = []


class _Model:
    __slots__ = ("graph",)

    def __init__(self, graph: _Graph) -> None:
        self.graph = graph


_models: dict[str, _Model] = {}


def _build_model(path: str) -> _Model:
    session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])

    def value_info(item: Any) -> _ValueInfo:
        return _ValueInfo(
            item.name,
            _ENUM_BY_ORT_TYPE.get(item.type, 1),
            item.shape,
        )

    return _Model(_Graph(
        [value_info(item) for item in session.get_inputs()],
        [value_info(item) for item in session.get_outputs()],
    ))


def load_model(path: Any, *args: Any, **kwargs: Any) -> _Model:
    key = str(path)
    model = _models.get(key)
    if model is None:
        model = _build_model(key)
        _models[key] = model
    return model


def load(path: Any, *args: Any, **kwargs: Any) -> _Model:
    return load_model(path, *args, **kwargs)


def _tensor_dtype_to_np_dtype(elem_type: int) -> Any:
    try:
        return np.dtype(_DTYPE_BY_ENUM[int(elem_type)])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(f"Tipo de tensor ONNX no soportado: {elem_type}") from exc


def _tensor_dtype_to_string(elem_type: int) -> str:
    return _tensor_dtype_to_np_dtype(elem_type).name


helper = types.SimpleNamespace(
    tensor_dtype_to_np_dtype=_tensor_dtype_to_np_dtype,
    tensor_dtype_to_string=_tensor_dtype_to_string,
)

# InsightFace hace `from onnx import numpy_helper`; solo se usa en inswapper,
# que no se ejecuta en esta aplicación.
numpy_helper = types.SimpleNamespace()
