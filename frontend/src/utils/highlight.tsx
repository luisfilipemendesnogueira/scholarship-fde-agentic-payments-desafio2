import { Children, type ReactNode } from "react";

export function highlightFacts(children: ReactNode): ReactNode {
  return Children.map(children, (child) => {
    if (typeof child !== "string") return child;
    return child
      .split(
        /(R\$\s*\d(?:[\d.,]*\d)?|\b\d{1,2}(?::|h)\d{2}\b|\b\d+(?:[.,]\d+)?\s+USDC(?:\s+de\s+teste)?\b)/gu,
      )
      .map((part, index) =>
        index % 2 ? <strong key={index}>{part}</strong> : part,
      );
  });
}
