import React, { useSyncExternalStore } from "react";
import english from "./en.json";

const key = "hemapwa.locale";
const listeners = new Set();
let language = "zh";
try {
  const saved = localStorage.getItem(key);
  language = saved === "en" || (!saved && navigator.language.startsWith("en")) ? "en" : "zh";
} catch { /* Storage may be disabled. */ }

function select(next) {
  language = next;
  document.documentElement.lang = next === "zh" ? "zh-CN" : "en";
  document.title = next === "zh" ? "血液科患者管理" : "HemaPWA · Hematology records";
  try { localStorage.setItem(key, next); } catch { /* Session only. */ }
  listeners.forEach(notify => notify());
}
select(language);

function subscribe(notify) {
  listeners.add(notify);
  return () => listeners.delete(notify);
}

export function useLocale() {
  return useSyncExternalStore(subscribe, () => language);
}

// Only format UI strings. Substitutions (including record text) are opaque.
export function t(source, ...values) {
  if (typeof source !== "string") return source;
  const text = language === "en" && Object.hasOwn(english, source) ? english[source] : source;
  let index = 0;
  return values.length ? text.replace(/\{\}/g, () => String(values[index++])) : text;
}

export function LanguageSwitch() {
  const current = useLocale();
  return <div className="lang-bar">
    <div role="group" aria-label="语言 / Language">
      {["zh", "en"].map(code => <button key={code} type="button" lang={code}
        aria-pressed={current === code} onClick={() => select(code)}>
        {code === "zh" ? "中文" : "English"}
      </button>)}
    </div>
  </div>;
}
