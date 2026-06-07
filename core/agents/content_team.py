from __future__ import annotations

from core.llm import LLMClient
from core.models import ContentContext


class BaseAgent:
    name: str = "Agent"
    role: str = "General agent"

    def __init__(self, llm: LLMClient) -> None:
        self.llm = llm

    @property
    def system_prompt(self) -> str:
        return f"당신은 {self.name}입니다. 역할: {self.role}. 한국어로 간결하고 실용적으로 답하세요."


class CEOAgent(BaseAgent):
    name = "CEO"
    role = "콘텐츠 전략 총괄, 목표 분해, 최종 품질 기준 설정"

    def plan(self, context: ContentContext) -> str:
        user_prompt = f"""
주제: {context.topic}
글 길이: {context.length} (약 {context.target_words}단어)

다음 JSON 형식으로 목차와 방향을 작성하세요:
{{
  "title": "글 제목",
  "sections": ["섹션1", "섹션2", "섹션3", "섹션4"],
  "tone": "글 톤 설명",
  "key_message": "독자가 얻어가야 할 핵심 메시지"
}}
"""
        return self.llm.complete(self.system_prompt, user_prompt)


class ResearcherAgent(BaseAgent):
    name = "Researcher"
    role = "자료 조사 및 핵심 포인트 추출"

    def research(self, context: ContentContext) -> str:
        user_prompt = f"""
주제: {context.topic}
목차/기획:
{context.outline}

위 주제에 대해 블로그 글 작성에 필요한 핵심 포인트 5~7개를 조사해 정리하세요.
- 각 포인트는 1~2문장
- 실용적인 예시 포함
- markdown 형식
"""
        return self.llm.complete(self.system_prompt, user_prompt)


class WriterAgent(BaseAgent):
    name = "Writer"
    role = "블로그 초안 작성"

    def write(self, context: ContentContext) -> str:
        user_prompt = f"""
주제: {context.topic}
목표 분량: 약 {context.target_words}단어
목차/기획:
{context.outline}

조사 자료:
{context.research}

위 내용을 바탕으로 블로그 초안을 markdown으로 작성하세요.
- 제목 포함
- 섹션별 소제목 사용
- 개발자 독자에게 실용적인 톤
"""
        return self.llm.complete(self.system_prompt, user_prompt)


class EditorAgent(BaseAgent):
    name = "Editor"
    role = "톤·구조·오타 검수 및 개선"

    def edit(self, context: ContentContext) -> str:
        feedback = context.feedback or "문장 흐름, 구조, 중복을 정리하고 가독성을 높이세요."
        user_prompt = f"""
주제: {context.topic}
검수 요청:
{feedback}

초안:
---
{context.draft}
---

위 초안을 검수하고 개선된 최종본 markdown을 작성하세요.
"""
        return self.llm.complete(self.system_prompt, user_prompt)


class SNSAgent(BaseAgent):
    name = "SNS Agent"
    role = "블로그 글에서 SNS 짧은 글 파생"

    def create_posts(self, context: ContentContext) -> str:
        user_prompt = f"""
주제: {context.topic}
최종 블로그 글:
{context.final_post}

위 글을 바탕으로 SNS용 짧은 글 {context.sns_count}개를 작성하세요.
- 각 글은 1~3문장
- 번호 목록 형식 (1. 2. 3.)
- 해시태그는 각 글 마지막에 2~3개
"""
        return self.llm.complete(self.system_prompt, user_prompt)
