// hackle-migration/analytics.ts
import * as amplitude from "@amplitude/analytics-browser";
import * as braze from "@braze/web-sdk";
import { createInstance, PropertyOperationsBuilder } from "@hackler/javascript-sdk";
import {
  EVENT_MAPPING,
  USER_PROPERTY_MAPPING,
  type EventRule,
  type HackleEventKey,
  type UserPropertyKey,
  type UserPropertyRule,
} from "./mapping";

const CONFIG = {
  appSdkKey: "HACKLE_APP_SDK_KEY", // 웹뷰 안에서 사용 (앱과 같은 키)
  webSdkKey: "HACKLE_WEB_SDK_KEY", // 일반 브라우저에서 사용
  stopAmplitudeFlagId: 0, // 기능 플래그 숫자 ID. 켜면 Amplitude 전송 중지
  stopBrazeFlagId: 0, // 켜면 Braze 전송 중지
  isWebView: (): boolean => navigator.userAgent.includes("MyApp"), // 앱의 기존 판별 방법으로 교체
  revenue: {
    hackleKey: "purchase", // 기존 이벤트와 겹치지 않는 키로 정한다
    toAmplitude: true, // 기존에 Amplitude revenue를 쓰던 경우만 true
    toBraze: true, // 기존에 Braze logPurchase를 쓰던 경우만 true
    currency: "KRW",
  },
};

const hackle = createInstance(CONFIG.isWebView() ? CONFIG.appSdkKey : CONFIG.webSdkKey);

// 플래그는 초기화 완료·포그라운드 전환 때만 판단한다. 판단 전·실패 시 false라 양쪽 전송이 유지된다.
let stopAmplitude = false;
let stopBraze = false;
function refreshFlags(): void {
  stopAmplitude = hackle.isFeatureOn(CONFIG.stopAmplitudeFlagId);
  stopBraze = hackle.isFeatureOn(CONFIG.stopBrazeFlagId);
}
// 웹뷰 안에서는 onInitialized()가 앱 SDK를 기다리지 않는다. 앱이 SDK 초기화 완료 후 페이지를 로딩해야 한다
void hackle.onInitialized().then(refreshFlags); // 초기화 완료 시점
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") refreshFlags(); // 다시 활성화될 때
});

type Props = Record<string, unknown>;
type HackleValue = string | number | boolean | Array<string | number>; // 배열 원소는 string·number만 허용(SDK 타입)

const MAX_LEN = 1024; // UTF-16 코드 유닛 기준
const MAX_PROPS = 128; // SDK가 보내는 최대 개수. 초과분은 dropped로 기록
const KEY_PATTERN = /^[a-zA-Z0-9_/|\-.]+$/;

export function truncate(s: string): string {
  if (s.length <= MAX_LEN) return s;
  let cut = MAX_LEN;
  const code = s.charCodeAt(cut - 1);
  if (code >= 0xd800 && code <= 0xdbff) cut -= 1; // 서로게이트 쌍 중간에서 자르지 않음
  return s.slice(0, cut);
}

function toScalar(v: unknown): string | number | boolean | undefined {
  if (typeof v === "string") return v === "" ? undefined : truncate(v);
  if (typeof v === "number") {
    if (!Number.isFinite(v)) return undefined;
    return Math.abs(v) >= 1e15 ? String(v) : v; // 15자리 초과는 문자열
  }
  if (typeof v === "boolean") return v;
  if (v instanceof Date) return v.toISOString();
  return undefined;
}

// 기존 도구로 보낼 속성: 이름만 바꾸고 값은 그대로
function renameKeys(props: Props | undefined, rename: Record<string, string> = {}): Props | undefined {
  if (!props) return undefined;
  const out: Props = {};
  Object.entries(props).forEach(([k, v]) => {
    out[rename[k] ?? k] = v;
  });
  return out;
}

export function toHackleProps(
  props: Props = {},
  rename: Record<string, string> = {},
): { props: Record<string, HackleValue>; dropped: string[] } {
  const out: Record<string, HackleValue> = {};
  const dropped: string[] = [];

  const put = (key: string, v: unknown, depth: number): void => {
    if (v === null || v === undefined) return;
    if (key.startsWith("$")) {
      dropped.push(key);
      return;
    }
    const scalar = toScalar(v);
    if (scalar !== undefined) {
      out[key] = scalar;
      return;
    }
    if (Array.isArray(v)) {
      const items = v
        .map(toScalar)
        .filter((x): x is string | number | boolean => x !== undefined)
        .map((x) => (typeof x === "boolean" ? String(x) : x)); // 불리언 원소는 문자열로
      if (items.length === v.length) out[key] = items;
      else out[key] = truncate(JSON.stringify(v)); // object 배열은 매핑표 규칙(필드별 배열·이벤트 분해)으로 처리하는 것이 원칙
      return;
    }
    if (typeof v === "object" && depth < 2) {
      Object.entries(v as Props).forEach(([k, x]) => put(`${key}_${k}`, x, depth + 1));
      return;
    }
    if (typeof v === "object") {
      out[key] = truncate(JSON.stringify(v));
      return;
    }
    dropped.push(key);
  };

  Object.entries(props).forEach(([k, v]) => {
    const key = rename[k] ?? k;
    if (!KEY_PATTERN.test(key) && /[가-힣]/.test(key)) {
      dropped.push(k); // 매핑표에 없는 한글 키
      return;
    }
    put(key, v, 0);
  });

  const keys = Object.keys(out);
  if (keys.length > MAX_PROPS) {
    keys.slice(MAX_PROPS).forEach((k) => {
      delete out[k];
      dropped.push(k);
    });
  }
  return { props: out, dropped };
}

export const analytics = {
  // hackleKey = 매핑표의 Hackle 이벤트 키. 기존 도구에는 그 도구의 원래 이름으로, 키가 있는 도구에만 보낸다
  // 매핑표에 없는 키로 부르면 컴파일 에러가 난다
  track(hackleKey: HackleEventKey, props?: Props, value?: number): void {
    const rule: EventRule = EVENT_MAPPING[hackleKey];
    if (rule?.amplitudeKey && !stopAmplitude) {
      amplitude.track(rule.amplitudeKey, renameKeys(props, rule.amplitudeProps));
    }
    if (rule?.brazeKey && !stopBraze) {
      braze.logCustomEvent(rule.brazeKey, renameKeys(props, rule.brazeProps) as Record<string, never> | undefined);
    }

    const { props: hp, dropped } = toHackleProps(props, rule?.hackleProps);
    if (dropped.length > 0 && !stopAmplitude) hp.migration_dropped_keys = dropped; // 병행 기간에만
    hackle.track({ key: hackleKey, value, properties: hp });
  },

  identify(userId: string): void {
    if (!stopAmplitude) amplitude.setUserId(userId);
    if (!stopBraze) braze.changeUser(userId);
    void hackle.setUserId(userId);
  },

  reset(): void {
    if (!stopAmplitude) amplitude.reset();
    void hackle.setUserId(undefined); // 로그아웃. resetUser는 서버의 사용자 속성까지 지운다
  },

  setUserProperty(key: UserPropertyKey, value: unknown, mode: "set" | "setOnce" = "set"): void {
    const rule: UserPropertyRule = USER_PROPERTY_MAPPING[key];
    if (rule?.amplitudeKey && !stopAmplitude) {
      const id = new amplitude.Identify();
      if (mode === "set") id.set(rule.amplitudeKey, value as never);
      else id.setOnce(rule.amplitudeKey, value as never);
      amplitude.identify(id);
    }
    if (rule?.brazeKey && !stopBraze && mode === "set") {
      braze.getUser()?.setCustomUserAttribute(rule.brazeKey, value as never);
    }

    const { props } = toHackleProps({ [rule?.hackleKey ?? key]: value });
    const ops = new PropertyOperationsBuilder();
    Object.entries(props).forEach(([k, v]) => (mode === "set" ? ops.set(k, v) : ops.setOnce(k, v)));
    void hackle.updateUserProperties(ops.build());
  },

  incrementUserProperty(key: UserPropertyKey, by: number): void {
    const rule: UserPropertyRule = USER_PROPERTY_MAPPING[key];
    if (rule?.amplitudeKey && !stopAmplitude) amplitude.identify(new amplitude.Identify().add(rule.amplitudeKey, by));
    if (rule?.brazeKey && !stopBraze) braze.getUser()?.incrementCustomUserAttribute(rule.brazeKey, by);
    void hackle.updateUserProperties(new PropertyOperationsBuilder().increment(rule?.hackleKey ?? key, by).build());
  },

  unsetUserProperty(key: UserPropertyKey): void {
    const rule: UserPropertyRule = USER_PROPERTY_MAPPING[key];
    if (rule?.amplitudeKey && !stopAmplitude) amplitude.identify(new amplitude.Identify().unset(rule.amplitudeKey));
    if (rule?.brazeKey && !stopBraze) braze.getUser()?.setCustomUserAttribute(rule.brazeKey, null);
    void hackle.updateUserProperties(new PropertyOperationsBuilder().unset(rule?.hackleKey ?? key).build());
  },

  revenue(productId: string, price: number, quantity = 1, props?: Props): void {
    const r = CONFIG.revenue;
    if (r.toAmplitude && !stopAmplitude) {
      amplitude.revenue(new amplitude.Revenue().setProductId(productId).setPrice(price).setQuantity(quantity));
    }
    if (r.toBraze && !stopBraze) {
      braze.logPurchase(productId, price, r.currency, quantity, props as Record<string, never> | undefined);
    }
    const { props: hp } = toHackleProps({ ...props, product_id: productId, quantity });
    hackle.track({ key: r.hackleKey, value: price * quantity, properties: hp });
  },
};