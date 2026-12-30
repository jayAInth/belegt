"use client";
import { Tooltip } from "radix-ui";
import type { ReactNode } from "react";

export const Tips = ({ children }: { children: ReactNode }) => (
  <Tooltip.Provider delayDuration={350} skipDelayDuration={100}>
    {children}
  </Tooltip.Provider>
);
