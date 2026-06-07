from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod

from dotenv import load_dotenv

load_dotenv()


class LLMClient(ABC):
    @abstractmethod
    def complete(self, system: str, user: str) -> str:
        raise NotImplementedError


class MockLLMClient(LLMClient):
    def complete(self, system: str, user: str) -> str:
        if "[YT:story_review]" in user:
            return json.dumps(
                {
                    "decision": "pass",
                    "score": 82,
                    "reason": "훅과 감정 arc가 채널 톤에 맞음",
                    "feedback": "",
                },
                ensure_ascii=False,
            )
        if "[YT:synopsis_review]" in user:
            return json.dumps(
                {
                    "decision": "pass",
                    "score": 78,
                    "reason": "씬 구성이 제작 가능하고 흐름이 자연스러움",
                    "feedback": "",
                },
                ensure_ascii=False,
            )
        if "[YT:idea_scout]" in user:
            return json.dumps(
                {
                    "selected_keyword": "사과",
                    "angle": "일상 속 사과가 가진 숨은 과학",
                    "hook": "사과 한 알이 떨어지기 전, 당신은 몇 번이나 놓쳤나요?",
                    "why_now": "가을 제철 + 건강 콘텐츠 수요",
                },
                ensure_ascii=False,
                indent=2,
            )
        if "[YT:idea_alternatives]" in user:
            return json.dumps(
                [
                    {"keyword": "배", "angle": "제철 과일 시리즈", "hook": "배 하나로 시작되는 이야기"},
                    {"keyword": "가을 산책", "angle": "감성 브이로그형", "hook": "낙엽 밟는 소리 ASMR"},
                    {"keyword": "아침 루틴", "angle": "습관 형성", "hook": "5분 루틴의 비밀"},
                ],
                ensure_ascii=False,
                indent=2,
            )
        if "[YT:story_writer]" in user:
            return (
                f"# {user.split('키워드:')[1].split()[0] if '키워드:' in user else '사과'} 이야기\n\n"
                "## 오프닝 훅\n"
                "사과 한 알, 그냥 먹기만 하셨나요?\n\n"
                "## 기\n"
                "제철 사과의 역사와 품종.\n\n"
                "## 승\n"
                "떨어지는 사과와 과학.\n\n"
                "## 전\n"
                "일상 속 선택의 순간.\n\n"
                "## 결\n"
                "다음 영상에서 배 이야기로 이어집니다.\n"
            )
        if "[YT:synopsis_writer]" in user:
            return (
                "## Synopsis\n"
                "사과 하나를 통해 일상과 과학을 연결하는 8분 스토리.\n\n"
                "## Conti\n"
                "1. 훅 — 사과 클로즈업\n"
                "2. 과수원 풍경\n"
                "3. 뉴턴 일화\n"
                "4. 품종 비교\n"
                "5. 떨어지는 순간 slow-mo\n"
                "6. CTA — 구독 유도\n"
            )
        if "[YT:art_director]" in user:
            return json.dumps(
                [
                    {
                        "order": 1,
                        "filename": "01_사과-크로즈업.md",
                        "cut_description": "사과 표면 클로즈업",
                        "image_prompt": "macro close-up of red apple, studio lighting",
                    },
                    {
                        "order": 2,
                        "filename": "02_사과-인서트1.md",
                        "cut_description": "과수원 와이드",
                        "image_prompt": "apple orchard wide shot, golden hour",
                    },
                ],
                ensure_ascii=False,
                indent=2,
            )
        if "[YT:thumbnail]" in user:
            return json.dumps(
                [
                    {"concept": "클로즈업", "text": "사과의 비밀", "prompt": "youtube thumbnail apple close-up"},
                    {"concept": "비교", "text": "3가지 품종", "prompt": "three apples comparison thumbnail"},
                    {"concept": "질문", "text": "알고 먹었나요?", "prompt": "question mark apple thumbnail"},
                ],
                ensure_ascii=False,
                indent=2,
            )
        if "[YT:hr]" in user:
            return (
                "이번 세션은 전체적으로 토큰 효율이 양호했습니다.\n\n"
                "- story_writer: 유지\n"
                "- story_reviewer: 유지\n"
                "- synopsis_writer: 프롬프트에 씬 수 명시 강화 검토\n"
            )
        if "[YT:brand_guard]" in user:
            return "아이디어가 채널 톤(친근·정보 밀도)에 부합합니다. 금지 주제 위반 없음."
        if "SNS" in user or "sns" in user.lower():
            return "\n".join(
                [
                    "1. AI 콘텐츠 팀은 역할 분담 + 승인 루프가 핵심입니다. #AI #콘텐츠",
                    "2. CLI로 먼저 테스트하고, 나중에 앱으로 확장하세요. #개발 #자동화",
                    "3. SQLite 하나면 로컬 MVP는 충분합니다. #SQLite #MVP",
                ]
            )
        if "목차" in user and "JSON" in user:
            return json.dumps(
                {
                    "title": "테스트 주제 블로그 글",
                    "sections": [
                        "왜 이 주제가 중요한가",
                        "핵심 개념 3가지",
                        "실전 적용 방법",
                        "마무리 및 다음 단계",
                    ],
                    "tone": "친근하고 실용적인 개발자 톤",
                },
                ensure_ascii=False,
                indent=2,
            )
        if "조사" in user or "research" in user.lower():
            return "\n".join(
                [
                    "## 핵심 포인트",
                    "1. 멀티에이전트는 역할 분담으로 품질과 속도를 동시에 올릴 수 있다.",
                    "2. CEO → Researcher → Writer → Editor 구조가 콘텐츠 팀 MVP에 적합하다.",
                    "3. 승인 게이트를 두면 자동화와 품질 관리를 균형 있게 가져갈 수 있다.",
                    "",
                    "## 참고 관점",
                    "- CLI-first로 시작하면 나중에 GUI로 확장하기 쉽다.",
                    "- SQLite로 task/approval/log를 저장하면 로컬 실험에 충분하다.",
                ]
            )
        if "초안" in user or "draft" in user.lower():
            return (
                "# 테스트 주제 블로그 글\n\n"
                "요즘 개발자들 사이에서 AI 에이전트 팀을 직접 구성해 보는 실험이 늘고 있습니다. "
                "핵심은 거창한 자동화가 아니라, 작은 콘텐츠 팀처럼 역할을 나누고 승인 흐름을 만드는 것입니다.\n\n"
                "## 왜 이 주제가 중요한가\n"
                "혼자 모든 일을 하면 병목이 생기지만, 역할을 나누면 기획·조사·작성·검수를 분리할 수 있습니다.\n\n"
                "## 핵심 개념 3가지\n"
                "1. CEO는 목표와 목차를 만든다.\n"
                "2. Researcher는 핵심 포인트를 정리한다.\n"
                "3. Writer와 Editor는 초안과 품질을 맡는다.\n\n"
                "## 실전 적용 방법\n"
                "터미널에서 먼저 MVP를 돌려보고, 괜찮으면 GUI로 확장하면 됩니다.\n\n"
                "## 마무리\n"
                "작은 콘텐츠 팀부터 시작해 보세요."
            )
        if "검수" in user or "edit" in user.lower():
            return user.split("---")[0].strip() + "\n\n*(Editor 검수 완료: 문장 흐름과 구조를 다듬었습니다.)*"
        return "Mock LLM response"


class OpenAILLMClient(LLMClient):
    def __init__(self, model: str | None = None) -> None:
        from openai import OpenAI

        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY가 설정되지 않았습니다.")
        self.client = OpenAI(api_key=api_key)
        self.model = model or os.getenv("LLM_MODEL") or "gpt-4o-mini"

    def complete(self, system: str, user: str) -> str:
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=0.7,
        )
        return response.choices[0].message.content or ""


class AnthropicLLMClient(LLMClient):
    def __init__(self, model: str | None = None) -> None:
        from anthropic import Anthropic

        api_key = os.getenv("ANTHROPIC_API_KEY")
        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY가 설정되지 않았습니다.")
        self.client = Anthropic(api_key=api_key)
        self.model = model or os.getenv("LLM_MODEL") or "claude-3-5-sonnet-latest"

    def complete(self, system: str, user: str) -> str:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            system=system,
            messages=[{"role": "user", "content": user}],
            temperature=0.7,
        )
        text_blocks = [block.text for block in response.content if block.type == "text"]
        return "\n".join(text_blocks)


def create_llm_client(provider: str | None = None, model: str | None = None) -> LLMClient:
    selected = (provider or os.getenv("LLM_PROVIDER") or "openai").lower()
    if selected == "mock":
        return MockLLMClient()
    if selected == "anthropic":
        return AnthropicLLMClient(model=model)
    if selected == "openai":
        return OpenAILLMClient(model=model)
    raise ValueError(f"지원하지 않는 LLM provider: {selected}")
