// hackle-migration/mapping.ts — 매핑표(events.csv·properties.csv)에서 생성. 예시 값
// 행동 하나 = 한 행. 키가 비어 있는 도구로는 보내지 않는다.
export interface EventRule {
  amplitudeKey?: string; // 기존 Amplitude 이벤트 이름
  brazeKey?: string; // 기존 Braze 커스텀 이벤트 이름
  hackleProps?: Record<string, string>; // 호출 속성 키 → Hackle 속성 키 (한글 키 등)
  amplitudeProps?: Record<string, string>; // 호출 속성 키 → 기존 Amplitude 속성 키 (이름이 다를 때만)
  brazeProps?: Record<string, string>; // 호출 속성 키 → 기존 Braze 속성 키 (이름이 다를 때만)
}

// 키 = Hackle 이벤트 키 (정규식 통과 키). 코드에서는 이 키로 analytics.track()을 부른다
export const EVENT_MAPPING = {
  Purchase_Completed: {
    amplitudeKey: "Purchase Completed",
    brazeKey: "구매완료",
    hackleProps: { 결제수단: "pay_method" },
  },
  Signup_Started: { amplitudeKey: "Signup Started" }, // Braze로는 보내지 않던 이벤트
  Coupon_Viewed: {}, // Hackle에만 보내는 새 이벤트도 여기에 등록한다
} satisfies Record<string, EventRule>;

// 매핑표에 없는 키로 analytics.track()을 부르면 컴파일 에러가 난다
export type HackleEventKey = keyof typeof EVENT_MAPPING;

export interface UserPropertyRule {
  hackleKey: string;
  amplitudeKey?: string;
  brazeKey?: string;
}

// 키 = 코드에서 부르는 속성 이름
export const USER_PROPERTY_MAPPING = {
  member_grade: { hackleKey: "member_grade", amplitudeKey: "member_grade", brazeKey: "회원등급" },
} satisfies Record<string, UserPropertyRule>;

export type UserPropertyKey = keyof typeof USER_PROPERTY_MAPPING;

// 이름을 조합해 부르는 경우(예: `${screen}_viewed`): 가능한 이름을 모두 매핑표에 올리고
// if (isHackleEventKey(key)) analytics.track(key) 처럼 확인한 뒤 넘긴다
export function isHackleEventKey(key: string): key is HackleEventKey {
  return key in EVENT_MAPPING;
}