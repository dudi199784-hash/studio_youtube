from __future__ import annotations

import json
from typing import Optional

from core.llm import LLMClient
from core.youtube.models import ChannelProfile, YouTubeContext


class YouTubeAgent:
    agent_id: str = "agent"
    name: str = "Agent"
    role: str = "General"

    def __init__(
        self,
        llm: LLMClient,
        channel: ChannelProfile,
        *,
        system_override: Optional[str] = None,
    ) -> None:
        self.llm = llm
        self.channel = channel
        self._system_override = system_override

    @property
    def system_prompt(self) -> str:
        if self._system_override:
            return self._system_override
        forbidden = ", ".join(self.channel.forbidden)
        return (
            f"당신은 {self.name}입니다. 역할: {self.role}.\n"
            f"채널: {self.channel.name}\n"
            f"컨셉: {self.channel.concept}\n"
            f"톤: {self.channel.tone}\n"
            f"타깃: {self.channel.audience}\n"
            f"금지: {forbidden}\n"
            "한국어로 답하세요."
        )


class BrandGuardAgent(YouTubeAgent):
    agent_id = "brand_guard"
    name = "Brand Guard"
    role = "채널 DNA·톤·금지 주제 준수 검증"

    def validate_idea(self, context: YouTubeContext) -> str:
        user = f"""
[YT:brand_guard]
인물(선수) 이름:
{context.idea or context.keyword}

스튜디오 도은 채널(인물 서사 애니메이션 MV)에 맞는지 3문장으로 평가하세요.
금지 주제 위반이 있으면 명시하세요.
"""
        return self.llm.complete(self.system_prompt, user)


class IdeaScoutAgent(YouTubeAgent):
    agent_id = "idea_scout"
    name = "Idea Scout"
    role = "인물(키워드) 검증·각도·훅 제안"

    def expand_keyword(self, context: YouTubeContext) -> str:
        user = f"""
[YT:idea_scout]
인물(선수) 이름: {context.keyword}

이 인물로 스튜디오 도은 뮤직비디오 1편을 기획합니다.
다음 JSON으로 답하세요:
{{
  "selected_keyword": "최종 인물명",
  "angle": "서사 각도 1문장",
  "hook": "첫 장면 훅",
  "why_now": "왜 이 인물인가"
}}
"""
        return self.llm.complete(self.system_prompt, user)

    def propose_alternatives(self, context: YouTubeContext, count: int, reason: str) -> str:
        user = f"""
[YT:idea_alternatives]
기존 인물: {context.keyword}
실패 사유: {reason}

새 인물(스포츠 선수) 아이디어 {count}개를 JSON 배열로 제시하세요:
[
  {{"keyword": "...", "angle": "...", "hook": "..."}},
  ...
]
"""
        return self.llm.complete(self.system_prompt, user)


class StoryWriterAgent(YouTubeAgent):
    agent_id = "story_writer"
    name = "Story Writer"
    role = "인물명 기반 서사 스토리"

    def write(self, context: YouTubeContext) -> str:
        feedback_block = f"\n검수 피드백 (반영 필수):\n{context.feedback}\n" if context.feedback else ""
        user = f"""
[YT:story_writer]
스포츠 선수 이름: {context.keyword}
{feedback_block}
선수 이름만 받았습니다. Instructions대로 일대기 스토리 전체를 작성하세요.
"""
        return self.llm.complete(self.system_prompt, user)


class StoryReviewerAgent(YouTubeAgent):
    agent_id = "story_reviewer"
    name = "Story Reviewer"
    role = "스토리 경쟁력 검수"

    def review(self, context: YouTubeContext) -> str:
        user = f"""
[YT:story_review]
인물: {context.keyword}
스토리:
{context.story}

스튜디오 도은 MV용 서사로서 감정 arc·구어체 독백·사실성·차별성을 검수하세요.
JSON만 출력:
{{
  "decision": "pass" 또는 "reject",
  "score": 0-100,
  "reason": "한 줄 요약",
  "feedback": "거부 시 구체적 수정 지시"
}}
score 70 이상이면 pass를 권장합니다.
"""
        return self.llm.complete(self.system_prompt, user)


class SynopsisWriterAgent(YouTubeAgent):
    agent_id = "synopsis_writer"
    name = "Synopsis Writer"
    role = "MV 시놉·Seedance 씬"

    def write(self, context: YouTubeContext) -> str:
        feedback_block = f"\n검수 피드백:\n{context.feedback}\n" if context.feedback else ""
        user = f"""
[YT:synopsis_writer]
인물(선수): {context.keyword}

아래는 일대기 스토리 전문입니다. Instructions의 STEP 1~3 형식을 반드시 따르세요.
씬은 8~12개, 인물 씬과 인서트 컷을 교차 배치하세요.

---
{context.story}
---
{feedback_block}
"""
        return self.llm.complete(self.system_prompt, user)


class SynopsisReviewerAgent(YouTubeAgent):
    agent_id = "synopsis_reviewer"
    name = "Synopsis Reviewer"
    role = "시놉·콘티 검수"

    def review(self, context: YouTubeContext) -> str:
        user = f"""
[YT:synopsis_review]
인물: {context.keyword}
시놉+씬 구성:
{context.synopsis}

{context.conti}

MV 제작 가능성·8~12씬·인서트 컷 비율·Seedance 프롬프트 완성도를 검수하세요.
JSON만 출력:
{{
  "decision": "pass" 또는 "reject",
  "score": 0-100,
  "reason": "...",
  "feedback": "..."
}}
"""
        return self.llm.complete(self.system_prompt, user)


class ArtDirectorAgent(YouTubeAgent):
    agent_id = "art_director"
    name = "Art Director"
    role = "컷별 참조 이미지"

    def generate_reference(self, context: YouTubeContext, scene: dict) -> str:
        """씬 블록 → 참조 이미지 (Images API 또는 프롬프트 확정)."""
        block = scene.get("raw_block") or scene.get("seedance_prompt", "")
        user = f"""
[YT:image_ref]
참조 이미지 생성해줘

인물: {context.keyword}

{block}
"""
        return self.llm.complete(self.system_prompt, user)

    def plan_scenes(self, context: YouTubeContext) -> str:
        """레거시 fallback — conti 파싱 실패 시."""
        user = f"""
[YT:art_director]
콘티:
{context.conti}

씬별 JSON 배열:
[
  {{
    "order": 1,
    "filename": "01_주제-인물.md",
    "cut_description": "...",
    "image_prompt": "영문 Seedance 스타일 프롬프트"
  }}
]
"""
        return self.llm.complete(self.system_prompt, user)


class ThumbnailDesignerAgent(YouTubeAgent):
    agent_id = "thumbnail_designer"
    name = "Thumbnail Designer"
    role = "썸네일 후보 3종"

    def design(self, context: YouTubeContext) -> str:
        user = f"""
[YT:thumbnail]
인물: {context.keyword}
스토리 요약:
{context.story[:800]}

썸네일 스타일: {self.channel.thumbnail_style}

애니메이션 MV 채널용 후보 3종 JSON:
[
  {{"concept": "...", "text": "썸네일 텍스트", "prompt": "영문 이미지 프롬프트"}},
  ...
]
"""
        return self.llm.complete(self.system_prompt, user)


class HRManagerAgent(YouTubeAgent):
    agent_id = "hr_manager"
    name = "HR Manager"
    role = "에이전트 실적 분석"

    def session_report(self, metrics_summary: str, recommendations: str) -> str:
        user = f"""
[YT:hr]
이번 프로젝트 에이전트 실적:
{metrics_summary}

시스템 추천:
{recommendations}

HR 관점 5문장 + bullet 3개.
"""
        return self.llm.complete(self.system_prompt, user)


def parse_json_list(text: str) -> list[dict]:
    raw = text.strip()
    if "```" in raw:
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
    try:
        data = json.loads(raw.strip())
        if isinstance(data, list):
            return data
    except json.JSONDecodeError:
        pass
    return []
