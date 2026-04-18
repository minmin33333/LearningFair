import datetime as dt
from dataclasses import dataclass, field
from typing import Optional

import matplotlib.pyplot as plt

# 한글 폰트 설정 (Windows: Malgun Gothic)
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

# -------------------------------
# 상수 정의
# -------------------------------
WEIGHTS = {
    "urgency": 10,
    "volume": 4,
    "difficulty": 3,
    "interest": 2,
    "major": 2,
}

REVIEW_TABLE = {
    1: 0.50,   # 1일 후: 정규의 50%
    3: 0.40,   # 3일 후: 40%
    7: 0.30,   # 7일 후: 30%
    14: 0.25,  # 14일 후: 25%
}

WEEKDAY_KR = ["월", "화", "수", "목", "금", "토", "일"]


# -------------------------------
# 유틸 함수
# -------------------------------
def display_width(text: str) -> int:
    """한글/한자 2칸, 그 외 1칸으로 간주한 표시 폭 계산"""
    width = 0
    for ch in text:
        if "\uAC00" <= ch <= "\uD7A3" or "\u4E00" <= ch <= "\u9FFF":
            width += 2
        else:
            width += 1
    return width


def pad(text: str, width: int) -> str:
    """한글 폭을 고려한 좌측 정렬 패딩"""
    return text + " " * max(width - display_width(text), 0)


def parse_datetime_custom(date_str: str, time_str: str, base_date: dt.date) -> dt.datetime:
    """
    MM/DD, HH:MM 형식을 datetime으로 변환.
    입력된 날짜가 기준 날짜보다 이전이면 다음 연도로 간주.
    """
    try:
        month, day = map(int, date_str.split("/"))
        hour, minute = map(int, time_str.split(":"))
        year = base_date.year
        exam_dt = dt.datetime(year, month, day, hour, minute)

        if exam_dt.date() < base_date:
            exam_dt = exam_dt.replace(year=year + 1)

        return exam_dt
    except (ValueError, IndexError):
        raise ValueError("날짜(MM/DD) 또는 시간(HH:MM) 형식이 올바르지 않아요.")


def get_int_input(prompt: str, min_val: int = 1, max_val: int = 5) -> int:
    """정수 입력 검증"""
    while True:
        try:
            value = int(input(prompt))
            if min_val <= value <= max_val:
                return value
            print(f"  ⚠️ {min_val}~{max_val} 사이의 숫자로 입력해 주세요.")
        except ValueError:
            print("  ⚠️ 숫자로 입력해 주세요.")


def get_yes_no_input(prompt: str) -> bool:
    """예/아니오 입력 검증"""
    while True:
        value = input(prompt).strip()
        if value in ("예", "아니오"):
            return value == "예"
        print("  ⚠️ '예' 또는 '아니오'로 입력해 주세요.")


def print_matrix_info() -> None:
    """의사결정 매트릭스 속성 및 가중치 안내"""
    print("\n📘 [ 의사결정 매트릭스 안내 ]")
    print("=" * 65)
    print(f"{pad('속성', 10)} | {'가중치':^6} | 설명")
    print("-" * 65)
    print(f"{pad('긴급도', 10)} | {'10':^6} | 시험이 가까울수록 높은 점수예요")
    print(f"{pad('분량', 10)} | {'4':^6} | 공부할 내용이 많을수록 높은 점수예요 (1~5)")
    print(f"{pad('난이도', 10)} | {'3':^6} | 어렵다고 느낄수록 높은 점수예요 (1~5)")
    print(f"{pad('흥미도', 10)} | {'2':^6} | 미루고 싶을수록 낮은 점수로 반영돼요")
    print(f"{pad('전공여부', 10)} | {'2':^6} | 전공 과목이면 더 높은 점수를 받아요")
    print("=" * 65)
    print("* 총점이 높을수록 우선순위가 높아져요 😊\n")


# -------------------------------
# 데이터 클래스
# -------------------------------
@dataclass
class Subject:
    name: str
    procrastination_level: int
    difficulty: int
    volume: int
    is_major: bool
    exam_date: Optional[dt.datetime] = None

    urgency_val: float = 3.0
    total_score: float = 0.0
    weight_ratio: float = 0.0
    allocated_hours: float = 0.0

    def calculate_subject_score(self) -> float:
        """과목 우선순위 총점 계산"""
        interest_val = 6 - self.procrastination_level
        major_val = 5 if self.is_major else 1

        self.total_score = (
            self.urgency_val * WEIGHTS["urgency"]
            + self.volume * WEIGHTS["volume"]
            + self.difficulty * WEIGHTS["difficulty"]
            + interest_val * WEIGHTS["interest"]
            + major_val * WEIGHTS["major"]
        )
        return self.total_score


@dataclass
class StudyTask:
    name: str
    task_type: str
    review_hours: float
    study_hours: float
    hours: float


# -------------------------------
# 핵심 스케줄러
# -------------------------------
@dataclass
class StudyScheduler:
    today_date: dt.date
    daily_hours: float
    subjects: list[Subject] = field(default_factory=list)
    daily_plan: dict[dt.date, list[StudyTask]] = field(default_factory=dict)

    def add_subject(self, subject: Subject) -> None:
        self.subjects.append(subject)

    def calculate_priority(self) -> None:
        """긴급도 계산 후 총점/비율/일일 배분 시간 계산"""
        if not self.subjects:
            return

        self._update_urgency_scores()

        total_sum = sum(subj.calculate_subject_score() for subj in self.subjects)

        for subj in self.subjects:
            subj.weight_ratio = (subj.total_score / total_sum) * 100 if total_sum > 0 else 0
            subj.allocated_hours = self.daily_hours * (subj.weight_ratio / 100)

        self.subjects.sort(key=lambda s: s.total_score, reverse=True)

    def _update_urgency_scores(self) -> None:
        """과목 간 상대 비교로 긴급도(1~5)를 계산"""
        current_dt = dt.datetime.combine(self.today_date, dt.time.min)

        hours_left = {
            subj.name: max((subj.exam_date - current_dt).total_seconds() / 3600, 0)
            for subj in self.subjects
            if subj.exam_date is not None
        }

        if not hours_left:
            for subj in self.subjects:
                subj.urgency_val = 3.0
            return

        min_hours = min(hours_left.values())
        max_hours = max(hours_left.values())

        for subj in self.subjects:
            if subj.name not in hours_left:
                subj.urgency_val = 3.0
                continue

            h = hours_left[subj.name]
            if max_hours == min_hours:
                subj.urgency_val = 5.0
            else:
                subj.urgency_val = 5.0 - ((h - min_hours) / (max_hours - min_hours)) * 4.0

    def _active_subjects_on(self, current_date: dt.date) -> list[Subject]:
        """해당 날짜 기준으로 시험이 끝나지 않은 과목만 반환"""
        return [
            subj
            for subj in self.subjects
            if subj.exam_date is None or current_date < subj.exam_date.date()
        ]

    def _allocate_hours(self, subjects: list[Subject], total_hours: float, digits: int = 1) -> list[tuple[Subject, float]]:
        """가중치 비율대로 총 시간을 나눠 배분"""
        if not subjects:
            return []

        total_weight = sum(subj.weight_ratio for subj in subjects)
        if total_weight <= 0:
            equal_hours = round(total_hours / len(subjects), digits)
            result = [(subj, equal_hours) for subj in subjects[:-1]]
            assigned = sum(h for _, h in result)
            result.append((subjects[-1], round(total_hours - assigned, digits)))
            return result

        result = []
        assigned = 0.0

        for i, subj in enumerate(subjects):
            if i < len(subjects) - 1:
                hours = round(total_hours * (subj.weight_ratio / total_weight), digits)
            else:
                hours = round(total_hours - assigned, digits)
            assigned += hours
            result.append((subj, hours))

        return result

    def generate_schedule(self, plan_days: int = 14) -> None:
        """에빙하우스 망각곡선 기반 일별 학습 스케줄 생성"""
        self.daily_plan.clear()
        start_date = self.today_date + dt.timedelta(days=1)

        for day_offset in range(plan_days):
            current_date = start_date + dt.timedelta(days=day_offset)
            active_subjects = self._active_subjects_on(current_date)

            if not active_subjects:
                continue

            if day_offset in REVIEW_TABLE:
                tasks = self._build_review_day_tasks(active_subjects, day_offset)
            else:
                label = "신규학습" if day_offset == 0 else "학습"
                tasks = self._build_normal_day_tasks(active_subjects, label)

            self.daily_plan[current_date] = tasks

    def _build_normal_day_tasks(self, subjects: list[Subject], label: str) -> list[StudyTask]:
        """일반 학습일 태스크 생성"""
        tasks = []
        for subj, hours in self._allocate_hours(subjects, self.daily_hours, digits=1):
            tasks.append(
                StudyTask(
                    name=subj.name,
                    task_type=label,
                    review_hours=0.0,
                    study_hours=hours,
                    hours=hours,
                )
            )
        return tasks

    def _build_review_day_tasks(self, subjects: list[Subject], day_offset: int) -> list[StudyTask]:
        """복습일 태스크 생성"""
        review_ratio = REVIEW_TABLE[day_offset]

        review_map = {
            subj.name: round(subj.allocated_hours * review_ratio, 2)
            for subj in subjects
        }
        total_review_hours = sum(review_map.values())
        remaining_hours = max(self.daily_hours - total_review_hours, 0)

        study_allocations = {
            subj.name: hours
            for subj, hours in self._allocate_hours(subjects, remaining_hours, digits=1)
        }

        tasks = []
        for subj in subjects:
            review_hours = review_map[subj.name]
            study_hours = study_allocations.get(subj.name, 0.0)
            total_hours = round(review_hours + study_hours, 1)

            tasks.append(
                StudyTask(
                    name=subj.name,
                    task_type=f"복습({day_offset}일차)",
                    review_hours=review_hours,
                    study_hours=study_hours,
                    hours=total_hours,
                )
            )

        if tasks:
            assigned_except_last = sum(task.hours for task in tasks[:-1])
            tasks[-1].hours = round(self.daily_hours - assigned_except_last, 1)
            tasks[-1].study_hours = round(tasks[-1].hours - tasks[-1].review_hours, 1)

        return tasks

    def print_priority_table(self) -> None:
        """우선순위 결과 출력"""
        print("\n📊 우선순위 계산이 완료되었어요!")
        print("=" * 65)
        print(f"   [우선순위 결과 - {self.today_date.strftime('%m/%d')} 기준]")
        print("=" * 65)
        print(f"{pad('순위', 6)} | {pad('과목명', 16)} | {pad('우선순위', 10)} | {pad('일 배분', 10)} | 시험일")
        print("-" * 65)

        for i, subj in enumerate(self.subjects, start=1):
            time_str = f"{subj.allocated_hours:.1f}시간"
            exam_str = subj.exam_date.strftime("%m/%d %H:%M") if subj.exam_date else "미정"
            print(
                f"{pad(str(i), 6)} | "
                f"{pad(subj.name, 16)} | "
                f"{subj.total_score:>10.2f} | "
                f"{pad(time_str, 10)} | "
                f"{exam_str}"
            )
            print("-" * 65)

        print(
            f"\n💡 하루 {self.daily_hours}시간을 "
            f"의사결정 매트릭스 기준으로 과목별로 나눠 배분했어요!"
        )

    def print_weekly_plan(self) -> None:
        """일별 스케줄 표 출력"""
        if not self.daily_plan:
            return

        print("\n" + "=" * 70)
        print("   🗓️ [ 에빙하우스 망각곡선 기반 학습 스케줄 ]")
        print("   복습 간격 : 학습 후 1일 -> 3일 -> 7일 -> 14일")
        print("   복습 비율 : 정규시간의 50% -> 40% -> 30% -> 25%")
        print("=" * 70)

        for date in sorted(self.daily_plan):
            tasks = self.daily_plan[date]
            weekday = WEEKDAY_KR[date.weekday()]
            is_review_day = any("복습" in task.task_type for task in tasks)
            day_label = "  [복습일 📚]" if is_review_day else ""

            print(f"\n  {date.strftime('%m/%d')} ({weekday}){day_label}")
            print(f"  {pad('과목', 16)} | {pad('유형', 14)} | {'복습':>5} | {'학습':>5} | {'합계':>5}")
            print("  " + "-" * 58)

            for task in tasks:
                review_text = f"{task.review_hours:.1f}h" if task.review_hours > 0 else "-"
                study_text = f"{task.study_hours:.1f}h" if task.study_hours > 0 else "-"
                print(
                    f"  {pad(task.name, 16)} | "
                    f"{pad(task.task_type, 14)} | "
                    f"{review_text:>5} | "
                    f"{study_text:>5} | "
                    f"{task.hours:.1f}h"
                )

            total_hours = sum(task.hours for task in tasks)
            print(f"  {pad('합계', 16)} |                |       |       | {total_hours:.1f}h")

    def visualize_results(self):
        if not self.subjects: return
    
        # 그래프 영역 분할 
        fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 7))

        # 1. 원형 그래프 
        names = [s.name for s in self.subjects]
        ratios = [s.weight_ratio for s in self.subjects]
        ax1.pie(ratios, labels=names, autopct='%1.1f%%', startangle=140, colors=plt.cm.Pastel1.colors)
        ax1.set_title(f"과목별 학습 시간 비중 (총 {self.daily_hours}h/일)")

        # 2. 산점도 
        # x축: 긴급도, y축: 난이도, 점 크기: 총점(우선순위)
        urgencies = [s.urgency_val for s in self.subjects]
        difficulties = [s.difficulty for s in self.subjects]
        sizes = [s.total_score * 10 for s in self.subjects] # 시각화를 위해 크기 확대
        
        scatter = ax2.scatter(urgencies, difficulties, s=sizes, alpha=0.5, c=range(len(self.subjects)), cmap='viridis')
        ax2.set_xlabel('긴급도 (1~5)')
        ax2.set_ylabel('난이도 (1~5)')
        ax2.set_title('긴급도 vs 난이도 분석 (점 크기=우선순위)')
        ax2.grid(True, linestyle='--', alpha=0.6)

        # 과목명 라벨 추가
        for i, txt in enumerate(names):
            ax2.annotate(txt, (urgencies[i], difficulties[i]), textcoords="offset points", xytext=(0,10), ha='center')

        plt.tight_layout()
        plt.show()

# -------------------------------
# 입력 처리
# -------------------------------
def input_today_date() -> dt.date:
    today_str = input("📅 오늘 날짜를 입력해 주세요 (MM/DD): ").strip()
    month, day = map(int, today_str.split("/"))
    return dt.date(dt.date.today().year, month, day)


def input_daily_hours() -> float:
    return float(input("⏰ 하루에 최대 몇 시간까지 공부할 수 있나요? : ").strip())


def input_plan_days(default: int = 14) -> int:
    plan_input = input("🗓️ 스케줄 기간을 입력해 주세요 (7 또는 14, Enter면 14일): ").strip()
    return int(plan_input) if plan_input else default


def input_subject(today: dt.date) -> Optional[Subject]:
    subj_name = input("\n✏️ 추가할 과목명을 입력해 주세요 (종료하려면 q): ").strip()
    if subj_name.lower() == "q":
        return None

    print(f"\n🌼 [{subj_name}] 과목 정보를 차근차근 입력해 볼게요!")

    procrastination_level = get_int_input(
        "Q1. 이 과목 공부를 얼마나 미루고 싶나요?\n"
        "    (1: 전혀 안 미루고 싶다 ~ 5: 정말 미루고 싶다) : "
    )

    difficulty = get_int_input(
        "Q2. 이 과목은 얼마나 어렵게 느껴지나요? (1~5): "
    )

    volume = get_int_input(
        "Q3. 이 과목의 공부량은 어느 정도인가요? (1~5): "
    )

    is_major = get_yes_no_input(
        "Q4. 이 과목은 전공 과목인가요? (예/아니오): "
    )

    exam_date = None
    exam_info = input(
        "Q5. 시험 일시가 정해져 있다면 입력해 주세요 (MM/DD HH:MM, 없으면 Enter): "
    ).strip()

    if exam_info:
        try:
            date_part, time_part = exam_info.split()
            exam_date = parse_datetime_custom(date_part, time_part, today)
        except ValueError as e:
            print(f"  ⚠️ {e} 시험일은 일단 '미정'으로 둘게요.")

    return Subject(
        name=subj_name,
        procrastination_level=procrastination_level,
        difficulty=difficulty,
        volume=volume,
        is_major=is_major,
        exam_date=exam_date,
    )


# -------------------------------
# 메인 실행
# -------------------------------
def main() -> None:
    print("🌟 === 셤포터즈: 지능형 시험공부 스케줄러 === 🌟")
    print("반가워요! 과목 정보를 입력하면 우선순위와 공부 계획을 함께 정리해드릴게요 😊")
    print_matrix_info()

    try:
        today = input_today_date()
        daily_hours = input_daily_hours()
        plan_days = input_plan_days()

        scheduler = StudyScheduler(today_date=today, daily_hours=daily_hours)

        while True:
            subject = input_subject(today)
            if subject is None:
                break
            scheduler.add_subject(subject)
            print(f"✅ '{subject.name}' 과목이 잘 등록되었어요!")

        if not scheduler.subjects:
            print("📭 아직 등록된 과목이 없어요. 다음에 다시 입력해 주세요!")
            return

        print("\n🔍 입력이 모두 끝났어요. 이제 결과를 계산해볼게요!\n")

        scheduler.calculate_priority()
        scheduler.generate_schedule(plan_days)
        scheduler.print_priority_table()
        scheduler.print_weekly_plan()

        print("\n🎨 마지막으로 과목별 학습 비중 차트를 보여드릴게요!")
        scheduler.visualize_results()

        print("\n💖 스케줄 생성이 완료되었어요. 오늘도 공부 파이팅입니다!")

    except Exception as e:
        print(f"😢 입력 중 오류가 발생했어요: {e}")


if __name__ == "__main__":
    main()
