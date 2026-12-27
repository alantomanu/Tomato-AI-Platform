"use client";

import {
  Children,
  isValidElement,
  useCallback,
  useEffect,
  useId,
  useMemo,
  useRef,
  useState,
  type ChangeEvent,
  type KeyboardEvent,
  type ReactNode,
  type SelectHTMLAttributes,
} from "react";
import { createPortal } from "react-dom";
import { cn } from "./lib/cn";

const SELECT_TRIGGER_HEIGHT_PX = 48;
const SELECT_MENU_MAX_HEIGHT_PX = 240;
const SELECT_MAX_WIDTH_PX = 360;
const SELECT_MENU_GAP_PX = 4;
const SELECT_OPTION_HEIGHT_PX = 40;
const SELECT_VIEWPORT_INSET_PX = 8;
const SELECT_TYPEAHEAD_RESET_MS = 500;

export interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label?: string;
  hideLabelVisually?: boolean;
}

interface SelectOption {
  value: string;
  label: string;
  disabled: boolean;
}

interface MenuBox {
  top: number;
  left: number;
  width: number;
  maxHeight: number;
}

function optionLabel(node: ReactNode): string {
  if (typeof node === "string" || typeof node === "number") {
    return String(node);
  }
  if (Array.isArray(node)) {
    return node.map(optionLabel).join("");
  }
  return "";
}

function collectOptions(children: ReactNode): SelectOption[] {
  const options: SelectOption[] = [];
  Children.forEach(children, (child) => {
    if (!isValidElement(child) || child.type !== "option") {
      return;
    }
    const props = child.props as {
      value?: string | number;
      disabled?: boolean;
      children?: ReactNode;
    };
    const label = optionLabel(props.children);
    options.push({
      value: props.value === undefined ? label : String(props.value),
      label,
      disabled: Boolean(props.disabled),
    });
  });
  return options;
}

function emitChange(
  onChange: SelectProps["onChange"],
  value: string,
): void {
  onChange?.({
    target: { value },
    currentTarget: { value },
  } as ChangeEvent<HTMLSelectElement>);
}

function measureMenu(trigger: HTMLElement): MenuBox {
  const rect = trigger.getBoundingClientRect();
  const width = Math.min(rect.width, SELECT_MAX_WIDTH_PX);
  const spaceBelow = window.innerHeight - rect.bottom - SELECT_MENU_GAP_PX;
  const spaceAbove = rect.top - SELECT_MENU_GAP_PX;
  const openUp = spaceBelow < 160 && spaceAbove > spaceBelow;
  const maxHeight = Math.min(
    SELECT_MENU_MAX_HEIGHT_PX,
    Math.max(SELECT_OPTION_HEIGHT_PX, openUp ? spaceAbove : spaceBelow),
  );
  const maxLeft = Math.max(SELECT_VIEWPORT_INSET_PX, window.innerWidth - width - SELECT_VIEWPORT_INSET_PX);
  return {
    top: openUp ? rect.top - SELECT_MENU_GAP_PX - maxHeight : rect.bottom + SELECT_MENU_GAP_PX,
    left: Math.min(Math.max(rect.left, SELECT_VIEWPORT_INSET_PX), maxLeft),
    width,
    maxHeight,
  };
}

function nextEnabledIndex(options: SelectOption[], start: number, delta: number): number {
  if (options.length === 0) {
    return 0;
  }
  let next = start;
  for (let step = 0; step < options.length; step += 1) {
    next = (next + delta + options.length) % options.length;
    if (!options[next]?.disabled) {
      return next;
    }
  }
  return start;
}

export function Select({
  label,
  hideLabelVisually,
  id,
  className,
  children,
  disabled,
  value,
  defaultValue,
  onChange,
  name,
}: SelectProps) {
  const uid = useId();
  const selectId = id ?? uid;
  const listboxId = `${selectId}-listbox`;
  const triggerRef = useRef<HTMLButtonElement>(null);
  const listRef = useRef<HTMLUListElement>(null);
  const typeaheadRef = useRef("");
  const typeaheadTimerRef = useRef<number | null>(null);
  const options = useMemo(() => collectOptions(children), [children]);
  const [uncontrolled, setUncontrolled] = useState(String(defaultValue ?? options[0]?.value ?? ""));
  const selectedValue = value === undefined ? uncontrolled : String(value);
  const selected = options.find((option) => option.value === selectedValue) ?? options[0];
  const [open, setOpen] = useState(false);
  const [activeIndex, setActiveIndex] = useState(0);
  const [menuBox, setMenuBox] = useState<MenuBox | null>(null);

  const close = useCallback(() => setOpen(false), []);

  const clearTypeahead = useCallback(() => {
    typeaheadRef.current = "";
    if (typeaheadTimerRef.current !== null) {
      window.clearTimeout(typeaheadTimerRef.current);
      typeaheadTimerRef.current = null;
    }
  }, []);

  const choose = useCallback(
    (next: string) => {
      if (value === undefined) {
        setUncontrolled(next);
      }
      emitChange(onChange, next);
      setOpen(false);
      triggerRef.current?.focus();
    },
    [onChange, value],
  );

  useEffect(() => () => clearTypeahead(), [clearTypeahead]);

  useEffect(() => {
    if (!open) {
      return;
    }
    const update = () => {
      if (triggerRef.current) {
        setMenuBox(measureMenu(triggerRef.current));
      }
    };
    update();
    const onPointer = (event: MouseEvent) => {
      const target = event.target as Node;
      if (triggerRef.current?.contains(target) || listRef.current?.contains(target)) {
        return;
      }
      close();
    };
    const onKey = (event: globalThis.KeyboardEvent) => {
      if (event.key === "Tab") {
        close();
        return;
      }
      if (event.key === "Escape") {
        event.preventDefault();
        close();
        triggerRef.current?.focus();
      }
    };
    window.addEventListener("resize", update);
    window.addEventListener("scroll", update, true);
    document.addEventListener("mousedown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      window.removeEventListener("resize", update);
      window.removeEventListener("scroll", update, true);
      document.removeEventListener("mousedown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [close, open]);

  useEffect(() => {
    if (!open) {
      return;
    }
    const selectedIndex = Math.max(
      0,
      options.findIndex((option) => option.value === selectedValue),
    );
    setActiveIndex(selectedIndex);
  }, [open, options, selectedValue]);

  useEffect(() => {
    if (!open) {
      return;
    }
    const item = listRef.current?.querySelector<HTMLElement>(`[data-index="${activeIndex}"]`);
    item?.scrollIntoView({ block: "nearest" });
  }, [activeIndex, open]);

  const jumpByTypeahead = (character: string) => {
    typeaheadRef.current = `${typeaheadRef.current}${character.toLowerCase()}`;
    const query = typeaheadRef.current;
    const matchIndex = options.findIndex(
      (option) => !option.disabled && option.label.toLowerCase().startsWith(query),
    );
    if (matchIndex >= 0) {
      setActiveIndex(matchIndex);
      if (!open) {
        setOpen(true);
      }
    }
    if (typeaheadTimerRef.current !== null) {
      window.clearTimeout(typeaheadTimerRef.current);
    }
    typeaheadTimerRef.current = window.setTimeout(() => {
      typeaheadRef.current = "";
      typeaheadTimerRef.current = null;
    }, SELECT_TYPEAHEAD_RESET_MS);
  };

  const onTriggerKey = (event: KeyboardEvent<HTMLButtonElement>) => {
    if (disabled) {
      return;
    }
    if (event.key === "ArrowDown" || event.key === "ArrowUp" || event.key === "Enter" || event.key === " ") {
      event.preventDefault();
      if (!open) {
        setOpen(true);
        return;
      }
      if (event.key === "ArrowDown") {
        setActiveIndex((current) => nextEnabledIndex(options, current, 1));
      } else if (event.key === "ArrowUp") {
        setActiveIndex((current) => nextEnabledIndex(options, current, -1));
      } else {
        const option = options[activeIndex];
        if (option && !option.disabled) {
          choose(option.value);
        }
      }
      return;
    }
    if (open && (event.key === "Home" || event.key === "End")) {
      event.preventDefault();
      const edge = event.key === "Home" ? 0 : options.length - 1;
      const start = event.key === "Home" ? -1 : options.length;
      const delta = event.key === "Home" ? 1 : -1;
      setActiveIndex(options[edge]?.disabled ? nextEnabledIndex(options, start, delta) : edge);
      return;
    }
    if (event.key.length === 1 && !event.ctrlKey && !event.metaKey && !event.altKey) {
      event.preventDefault();
      jumpByTypeahead(event.key);
    }
  };

  const menu =
    open && menuBox && typeof document !== "undefined"
      ? createPortal(
          <ul
            ref={listRef}
            id={listboxId}
            role="listbox"
            aria-labelledby={label ? `${selectId}-label` : undefined}
            className="fixed z-50 overflow-y-auto overscroll-contain rounded-lg border border-outline bg-surface py-1 shadow-lg"
            style={{
              top: menuBox.top,
              left: menuBox.left,
              width: menuBox.width,
              maxHeight: menuBox.maxHeight,
            }}
          >
            {options.map((option, index) => {
              const isSelected = option.value === selectedValue;
              const isActive = index === activeIndex;
              return (
                <li key={`${option.value}-${index}`} role="presentation">
                  <button
                    type="button"
                    role="option"
                    tabIndex={-1}
                    data-index={index}
                    aria-selected={isSelected}
                    disabled={option.disabled}
                    className={cn(
                      "flex w-full items-center truncate px-3 text-left text-sm",
                      isSelected
                        ? "bg-primary-50 font-medium text-primary-700"
                        : "text-onSurface",
                      isActive && !isSelected ? "bg-surfaceContainer" : "",
                      !isSelected ? "hover:bg-surfaceContainer" : "",
                    )}
                    style={{ height: SELECT_OPTION_HEIGHT_PX }}
                    onMouseEnter={() => setActiveIndex(index)}
                    onClick={() => choose(option.value)}
                  >
                    {option.label}
                  </button>
                </li>
              );
            })}
          </ul>,
          document.body,
        )
      : null;

  return (
    <div className={cn("w-full max-w-[360px]", className)}>
      {label ? (
        <label
          id={`${selectId}-label`}
          htmlFor={selectId}
          className={cn(
            "mb-1.5 block text-sm font-medium text-onSurface",
            hideLabelVisually && "sr-only",
          )}
        >
          {label}
        </label>
      ) : null}
      {name ? <input type="hidden" name={name} value={selectedValue} /> : null}
      <button
        ref={triggerRef}
        id={selectId}
        type="button"
        role="combobox"
        aria-expanded={open}
        aria-controls={listboxId}
        aria-haspopup="listbox"
        disabled={disabled}
        className="box-border flex w-full items-center justify-between gap-2 rounded-lg border border-outline bg-surfaceLow px-3 text-left text-sm text-onSurface shadow-sm outline-none transition focus:border-primary-500 focus:ring-2 focus:ring-primary-200/60 disabled:cursor-not-allowed disabled:opacity-50"
        style={{ height: SELECT_TRIGGER_HEIGHT_PX }}
        onClick={() => {
          if (!disabled) {
            setOpen((current) => !current);
          }
        }}
        onKeyDown={onTriggerKey}
      >
        <span className="min-w-0 truncate">{selected?.label ?? ""}</span>
        <span aria-hidden className="text-onSurfaceVariant">
          ▾
        </span>
      </button>
      {menu}
    </div>
  );
}
