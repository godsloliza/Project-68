from typing import Annotated, Literal, Self

from pydantic import BaseModel, Field, StringConstraints, model_validator

from app.schemas.common import InputModel

ElementKind = Literal["function", "class", "loop", "nested_loop", "condition", "recursion",
                      "call", "no_call"]
NAMED = {"function", "call", "no_call"}  # ต้องมีชื่อ
MAY_BE_NAMED = NAMED | {"class", "recursion"}
Percent = Annotated[int, Field(ge=0, le=100)]


class Weights(InputModel):
    tests: Percent = 70
    compile: Percent = 10
    structure: Percent = 20
    quality: Percent = 0


class Element(InputModel):
    kind: ElementKind
    name: Annotated[str, StringConstraints(
        strip_whitespace=True, max_length=80,
        pattern=r"^([^\W\d]\w*(\.[^\W\d]\w*)*)?$")] = ""
    deduct: Percent = 0  # ร้อยละของคะแนนเต็มที่หักเมื่อขาด
    hidden: bool = False  # นักศึกษาเห็นเพียงว่ามีข้อกำหนดที่ไม่เปิดเผย

    @model_validator(mode="after")
    def name_fits_the_kind(self) -> Self:
        if self.kind in NAMED and not self.name:
            raise ValueError("name is required")
        if self.name and self.kind not in MAY_BE_NAMED:
            raise ValueError("this kind has no name")
        if self.kind == "no_call" and not self.deduct:
            raise ValueError("no_call needs a deduction")
        return self


class Rubric(InputModel):
    weights: Weights = Field(default_factory=Weights)
    failed_cap: Percent = 30  # เพดานคะแนนรวมของโค้ดที่คอมไพล์ไม่ผ่าน
    elements: Annotated[list[Element], Field(max_length=20)] = []

    @model_validator(mode="after")
    def adds_up(self) -> Self:
        weights = self.weights
        if weights.tests + weights.compile + weights.structure + weights.quality != 100:
            raise ValueError("weights must add up to 100")
        if not weights.tests and not weights.structure:
            raise ValueError("tests or structure needs a weight")
        if len({(item.kind, item.name) for item in self.elements}) != len(self.elements):
            raise ValueError("elements must be different")
        return self


class RubricIn(InputModel):
    rubric: Rubric | None  # None = กลับไปใช้คะแนนจาก test case อย่างเดียว


class RubricSummary(BaseModel):
    """ที่ทุกคนที่เห็นงานเห็นได้ ข้อที่ไม่เปิดเผยถูกตัดออกจากของนักศึกษา"""

    weights: Weights
    failed_cap: int
    elements: list[Element]
    hidden_elements: int
