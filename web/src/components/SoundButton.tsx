"use client";

import { useSyncExternalStore } from "react";

import { onSoundsChange, playSound, setSoundsOn, soundsOn } from "@/lib/sounds";

import { useT } from "./Language";

/** 🔊 / 🔇: all sounds on or off, remembered in this browser. Turning them on plays a tap, so you hear how loud it is. */
export function SoundButton() {
  const t = useT();
  const on = useSyncExternalStore(onSoundsChange, soundsOn, () => true);
  const name = on
    ? t("Sounds are on. Turn them off", "Звук включён. Выключить")
    : t("Sounds are off. Turn them on", "Звук выключен. Включить");
  return (
    <button
      type="button"
      data-sounds={on ? "on" : "off"}
      aria-label={name}
      title={name}
      onClick={() => {
        setSoundsOn(!on);
        if (!on) playSound("move");
      }}
      className="inline-flex size-11 shrink-0 items-center justify-center rounded-lg border-2 border-ink/20 text-xl leading-none hover:border-ink"
    >
      <span aria-hidden="true">{on ? "🔊" : "🔇"}</span>
    </button>
  );
}
