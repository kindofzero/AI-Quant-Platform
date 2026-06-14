from __future__ import annotations

import sys
import tkinter as tk
from typing import Any


def _native_tk_toplevel_hwnd(window: tk.Misc) -> int:
    """Return the real Windows top-level HWND for Tk windows."""
    if not sys.platform.startswith("win"):
        return 0
    try:
        import ctypes

        hwnd = int(window.winfo_id())
        parent = int(ctypes.windll.user32.GetParent(hwnd) or 0)
        return parent or hwnd
    except Exception:
        return 0


class WindowController:
    """Windows taskbar, single-instance, and auxiliary-window helpers."""

    def __init__(self, gui: Any) -> None:
        object.__setattr__(self, "gui", gui)

    def __getattr__(self, name: str) -> Any:
        return getattr(self.gui, name)

    def __setattr__(self, name: str, value: Any) -> None:
        setattr(self.gui, name, value)

    def _schedule_taskbar_auxiliary_sweep(self) -> None:
        """Repeat taskbar cleanup while Tk finishes creating internal monitor HWNDs."""
        if not sys.platform.startswith("win"):
            return
        delays_ms = (0, 600, 1200, 3000, 7000, 15000, 30000, 60000, 120000, 300000)
        for delay_ms in delays_ms:
            try:
                self.root.after(delay_ms, self._mark_tk_service_windows_as_auxiliary)
            except tk.TclError:
                break

    def _acquire_single_instance_lock(self) -> bool:
        """Allow only one main desktop GUI instance per Windows session."""
        if not sys.platform.startswith("win"):
            return True
        try:
            import ctypes
            from ctypes import wintypes

            kernel32 = ctypes.windll.kernel32
            kernel32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
            kernel32.CreateMutexW.restype = wintypes.HANDLE
            kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
            kernel32.CloseHandle.restype = wintypes.BOOL
            handle = kernel32.CreateMutexW(None, False, "Local\\AIQuantPlatformDesktopGui")
            if not handle:
                return True
            if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
                try:
                    ctypes.windll.user32.MessageBoxW(
                        None,
                        "AI Quant Platform вже запущена. Закрий активне вікно або зупини процес перед повторним запуском.",
                        "AI Quant Platform",
                        0x40,
                    )
                except Exception:
                    pass
                try:
                    kernel32.CloseHandle(handle)
                except Exception:
                    pass
                return False
            self._single_instance_mutex_handle = int(handle)
            return True
        except Exception:
            return True

    def _release_single_instance_lock(self) -> None:
        if not sys.platform.startswith("win") or not self._single_instance_mutex_handle:
            return
        try:
            import ctypes
            from ctypes import wintypes

            ctypes.windll.kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
            ctypes.windll.kernel32.CloseHandle.restype = wintypes.BOOL
            ctypes.windll.kernel32.CloseHandle(int(self._single_instance_mutex_handle))
        except Exception:
            pass
        self._single_instance_mutex_handle = None

    def _set_main_window_taskbar_style(self) -> None:
        if not sys.platform.startswith("win"):
            return

        def apply_style() -> None:
            try:
                import ctypes

                hwnd = _native_tk_toplevel_hwnd(self.root)
                if not hwnd:
                    return
                gwl_exstyle = -20
                ws_ex_appwindow = 0x00040000
                ws_ex_toolwindow = 0x00000080
                swp_nosize = 0x0001
                swp_nomove = 0x0002
                swp_nozorder = 0x0004
                swp_noactivate = 0x0010
                swp_framechanged = 0x0020
                get_window_long = ctypes.windll.user32.GetWindowLongW
                set_window_long = ctypes.windll.user32.SetWindowLongW
                set_window_pos = ctypes.windll.user32.SetWindowPos
                current = int(get_window_long(hwnd, gwl_exstyle))
                desired = (current | ws_ex_appwindow) & ~ws_ex_toolwindow
                if desired != current:
                    set_window_long(hwnd, gwl_exstyle, desired)
                    set_window_pos(
                        hwnd,
                        0,
                        0,
                        0,
                        0,
                        0,
                        swp_nosize | swp_nomove | swp_nozorder | swp_noactivate | swp_framechanged,
                    )
                self._mark_tk_service_windows_as_auxiliary()
            except Exception:
                pass

        try:
            apply_style()
            self.root.after_idle(apply_style)
            self.root.after(160, apply_style)
        except tk.TclError:
            pass

    def _mark_tk_service_windows_as_auxiliary(self) -> None:
        """Prevent internal Tk helper windows from appearing as taskbar previews."""
        if not sys.platform.startswith("win"):
            return
        try:
            import ctypes
            import os
            from ctypes import wintypes

            user32 = ctypes.windll.user32
            enum_windows = user32.EnumWindows
            enum_child_windows = user32.EnumChildWindows
            enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
            get_pid = user32.GetWindowThreadProcessId
            get_class_name = user32.GetClassNameW
            get_window_long = user32.GetWindowLongW
            get_window_long.argtypes = (wintypes.HWND, ctypes.c_int)
            get_window_long.restype = ctypes.c_long
            get_window_text_length = user32.GetWindowTextLengthW
            get_window_text = user32.GetWindowTextW
            get_window = user32.GetWindow
            get_parent = user32.GetParent
            is_window_visible = user32.IsWindowVisible
            set_window_long = user32.SetWindowLongW
            set_window_long.argtypes = (wintypes.HWND, ctypes.c_int, ctypes.c_long)
            set_window_long.restype = ctypes.c_long
            set_window_pos = user32.SetWindowPos
            set_window_pos.argtypes = (
                wintypes.HWND,
                wintypes.HWND,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_uint,
            )
            set_window_pos.restype = wintypes.BOOL
            show_window = user32.ShowWindow
            try:
                ole32 = ctypes.oledll.ole32
            except Exception:
                ole32 = None
            try:
                set_window_long_ptr = user32.SetWindowLongPtrW
                set_window_long_ptr.argtypes = (wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t)
                set_window_long_ptr.restype = ctypes.c_ssize_t
            except AttributeError:
                set_window_long_ptr = user32.SetWindowLongW
                set_window_long_ptr.argtypes = (wintypes.HWND, ctypes.c_int, ctypes.c_long)
                set_window_long_ptr.restype = ctypes.c_long

            main_hwnd = _native_tk_toplevel_hwnd(self.root)
            if not main_hwnd:
                return
            main_hwnd_int = int(main_hwnd)
            current_pid = os.getpid()
            gwl_exstyle = -20
            gwlp_hwndparent = -8
            ws_ex_appwindow = 0x00040000
            ws_ex_toolwindow = 0x00000080
            ws_ex_noactivate = 0x08000000
            swp_flags = 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020
            gw_owner = 4
            internal_classes = {
                "TtkMonitorClass",
                "TclNotifier",
                "EmbeddedMenuWindowClass",
                "MenuWindowClass",
                "IME",
                "MSCTFIME UI",
                "TkTopLevel",
                "ConsoleWindowClass",
            }
            internal_titles = {
                "TtkMonitorWindow",
                "Default IME",
                "MSCTFIME UI",
                "EmbeddedMenuWindow",
                "MenuWindow",
            }

            def delete_taskbar_tab(hwnd: int) -> None:
                """Remove already-registered helper HWNDs from Windows taskbar thumbnails."""
                if ole32 is None:
                    return
                taskbar = ctypes.c_void_p()

                class GUID(ctypes.Structure):
                    _fields_ = [
                        ("Data1", wintypes.DWORD),
                        ("Data2", wintypes.WORD),
                        ("Data3", wintypes.WORD),
                        ("Data4", ctypes.c_ubyte * 8),
                    ]

                    def __init__(self, value: str) -> None:
                        import uuid

                        guid = uuid.UUID(value)
                        bytes_le = guid.bytes_le
                        super().__init__(
                            int.from_bytes(bytes_le[0:4], "little"),
                            int.from_bytes(bytes_le[4:6], "little"),
                            int.from_bytes(bytes_le[6:8], "little"),
                            (ctypes.c_ubyte * 8).from_buffer_copy(bytes_le[8:16]),
                        )

                clsid_taskbar = GUID("{56FDF344-FD6D-11d0-958A-006097C9A090}")
                iid_taskbar = GUID("{56FDF342-FD6D-11d0-958A-006097C9A090}")
                clsctx_all = 0x17
                try:
                    ole32.CoInitialize(None)
                except Exception:
                    pass
                try:
                    hr = ole32.CoCreateInstance(
                        ctypes.byref(clsid_taskbar),
                        None,
                        clsctx_all,
                        ctypes.byref(iid_taskbar),
                        ctypes.byref(taskbar),
                    )
                    if int(hr) < 0 or not taskbar.value:
                        return
                    vtable = ctypes.cast(taskbar, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
                    hr_init = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p)(vtable[3])
                    delete_tab = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, wintypes.HWND)(vtable[5])
                    release = ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(vtable[2])
                    hr_init(taskbar)
                    delete_tab(taskbar, wintypes.HWND(hwnd))
                    release(taskbar)
                except Exception:
                    pass

            def window_class(hwnd: int) -> str:
                buffer = ctypes.create_unicode_buffer(256)
                get_class_name(hwnd, buffer, 256)
                return buffer.value

            def window_title(hwnd: int) -> str:
                length = int(get_window_text_length(hwnd))
                if length <= 0:
                    return ""
                buffer = ctypes.create_unicode_buffer(length + 1)
                get_window_text(hwnd, buffer, length + 1)
                return buffer.value

            def clear_child_appwindow_tabs(parent_hwnd: int) -> None:
                def child_callback(child_hwnd: int, _child_lparam: int) -> bool:
                    child_int = int(child_hwnd)
                    current = int(get_window_long(child_int, gwl_exstyle))
                    if current & ws_ex_appwindow:
                        set_window_long(child_int, gwl_exstyle, current & ~ws_ex_appwindow)
                        set_window_pos(child_int, 0, 0, 0, 0, 0, swp_flags)
                    delete_taskbar_tab(child_int)
                    return True

                enum_child_windows(int(parent_hwnd), enum_proc(child_callback), 0)

            def callback(hwnd: int, _lparam: int) -> bool:
                pid = wintypes.DWORD()
                get_pid(hwnd, ctypes.byref(pid))
                if int(pid.value) != current_pid:
                    return True
                hwnd_int = int(hwnd)
                if hwnd_int == int(main_hwnd):
                    return True
                cls_name = window_class(hwnd_int)
                owner = int(get_window(hwnd_int, gw_owner) or 0)
                parent = int(get_parent(hwnd_int) or 0)
                title = window_title(hwnd_int).strip()
                visible = bool(is_window_visible(hwnd_int))
                is_internal = (
                    cls_name in internal_classes
                    or title in internal_titles
                    or title.startswith("Tk")
                    or not title
                    or bool(owner)
                    or bool(parent)
                    or not visible
                )
                if not is_internal:
                    return True
                current = int(get_window_long(hwnd_int, gwl_exstyle))
                desired = (current | ws_ex_toolwindow | ws_ex_noactivate) & ~ws_ex_appwindow
                if desired != current:
                    set_window_long(hwnd_int, gwl_exstyle, desired)
                try:
                    set_window_long_ptr(hwnd_int, gwlp_hwndparent, main_hwnd_int)
                except Exception:
                    pass
                # Hidden Tk/ttk service windows can still linger as blank Windows
                # taskbar thumbnails. Make them true auxiliary/no-activate windows,
                # hide them, and explicitly unregister the thumbnail after style changes.
                if (cls_name in internal_classes or title in internal_titles) and cls_name not in {"MenuWindowClass", "EmbeddedMenuWindowClass"}:
                    show_window(hwnd_int, 0)  # SW_HIDE
                set_window_pos(hwnd_int, 0, 0, 0, 0, 0, swp_flags)
                delete_taskbar_tab(hwnd_int)
                clear_child_appwindow_tabs(hwnd_int)
                self.root.after(250, lambda h=hwnd_int: delete_taskbar_tab(h))
                self.root.after(1500, lambda h=hwnd_int: delete_taskbar_tab(h))
                return True

            enum_windows(enum_proc(callback), 0)
            clear_child_appwindow_tabs(int(main_hwnd))
        except Exception:
            pass

    def _mark_auxiliary_window(self, window: tk.Toplevel, owner: tk.Misc | None = None) -> None:
        """Keep helper dialogs attached to the main app instead of creating taskbar duplicates."""
        try:
            window.transient(owner or self.root)
        except tk.TclError:
            pass
        if not sys.platform.startswith("win"):
            return

        def apply_style() -> None:
            try:
                import ctypes

                hwnd = _native_tk_toplevel_hwnd(window)
                if not hwnd:
                    return
                gwl_exstyle = -20
                ws_ex_appwindow = 0x00040000
                ws_ex_toolwindow = 0x00000080
                swp_nosize = 0x0001
                swp_nomove = 0x0002
                swp_nozorder = 0x0004
                swp_noactivate = 0x0010
                swp_framechanged = 0x0020
                get_window_long = ctypes.windll.user32.GetWindowLongW
                set_window_long = ctypes.windll.user32.SetWindowLongW
                set_window_pos = ctypes.windll.user32.SetWindowPos
                current = int(get_window_long(hwnd, gwl_exstyle))
                desired = (current | ws_ex_toolwindow) & ~ws_ex_appwindow
                if desired != current:
                    set_window_long(hwnd, gwl_exstyle, desired)
                    set_window_pos(
                        hwnd,
                        0,
                        0,
                        0,
                        0,
                        0,
                        swp_nosize | swp_nomove | swp_nozorder | swp_noactivate | swp_framechanged,
                    )
            except Exception:
                pass

        try:
            apply_style()
            window.after_idle(apply_style)
            window.after(80, apply_style)
            self.root.after(120, self._mark_tk_service_windows_as_auxiliary)
        except tk.TclError:
            pass

    def _maximize_root_window(self) -> None:
        """Open the main desktop workspace maximized without borderless fullscreen."""
        try:
            if str(self.root.state()).lower() == "zoomed":
                return
        except tk.TclError:
            pass
        try:
            self.root.update_idletasks()
        except tk.TclError:
            pass
        if sys.platform.startswith("win"):
            try:
                import ctypes

                hwnd = _native_tk_toplevel_hwnd(self.root)
                self.root.deiconify()
                try:
                    self.root.state("zoomed")
                except tk.TclError:
                    pass
                self._set_main_window_taskbar_style()
                ctypes.windll.user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
                try:
                    self.root.lift()
                    self.root.focus_force()
                except tk.TclError:
                    pass
                return
            except (OSError, tk.TclError, ValueError):
                pass
        try:
            self.root.state("zoomed")
            self.root.deiconify()
            self._set_main_window_taskbar_style()
            if str(self.root.state()).lower() == "zoomed":
                return
        except tk.TclError:
            pass
        try:
            self.root.attributes("-zoomed", True)
            self.root.deiconify()
            self._set_main_window_taskbar_style()
            if str(self.root.state()).lower() == "zoomed":
                return
        except tk.TclError:
            pass
        try:
            self.root.deiconify()
            self._set_main_window_taskbar_style()
        except tk.TclError:
            pass
        self._set_root_to_work_area_geometry()

    def _schedule_root_maximize(self) -> None:
        for delay_ms in (150, 900, 2500, 5000):
            self.root.after(delay_ms, self._maximize_root_window)

    def _set_windows_app_id(self) -> None:
        if sys.platform != "win32":
            return
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("AIQuantPlatform.TradingTerminal")
        except Exception:
            return

    def _raise_auxiliary_window(self, window: tk.Toplevel, *, topmost_ms: int = 700) -> None:
        """Make helper/info windows visible without leaving them permanently always-on-top."""
        try:
            window.deiconify()
            window.lift(self.root)
            window.focus_force()
            window.attributes("-topmost", True)
            window.after(topmost_ms, lambda w=window: w.winfo_exists() and w.attributes("-topmost", False))
        except tk.TclError:
            pass

    def _set_root_to_work_area_geometry(self) -> None:
        try:
            x, y, width, height = self._detect_work_area_geometry()
            self.root.geometry(f"{width}x{height}+{x}+{y}")
        except tk.TclError:
            return

    def _detect_work_area_geometry(self) -> tuple[int, int, int, int]:
        if sys.platform.startswith("win"):
            try:
                import ctypes
                from ctypes import wintypes

                class RECT(ctypes.Structure):
                    _fields_ = [
                        ("left", wintypes.LONG),
                        ("top", wintypes.LONG),
                        ("right", wintypes.LONG),
                        ("bottom", wintypes.LONG),
                    ]

                rect = RECT()
                if ctypes.windll.user32.SystemParametersInfoW(0x0030, 0, ctypes.byref(rect), 0):  # SPI_GETWORKAREA
                    width = max(1220, int(rect.right - rect.left))
                    height = max(760, int(rect.bottom - rect.top))
                    return int(rect.left), int(rect.top), width, height
            except (OSError, ValueError):
                pass
        width = max(1220, int(self.root.winfo_screenwidth()))
        height = max(760, int(self.root.winfo_screenheight()))
        return 0, 0, width, height

    def _focus_main_tab(self, title: str) -> None:
        if self.main_notebook is None:
            return
        tab = self.main_tab_map.get(title)
        if tab is None:
            return
        try:
            self.main_notebook.select(tab)
            self.root.lift()
            self.root.focus_force()
            self.status_var.set(f"Відкрито вкладку: {title}")
        except tk.TclError:
            return

    def _on_root_resized(self, _event: tk.Event[tk.Misc]) -> None:
        if not self._layout_ready:
            return
        if self._responsive_layout_job is not None:
            try:
                self.root.after_cancel(self._responsive_layout_job)
            except tk.TclError:
                pass
        self._responsive_layout_job = self.root.after(120, self._refresh_responsive_layout)

    def _finalize_responsive_layout(self) -> None:
        self._layout_ready = True
        self._refresh_responsive_layout(force_sidebar=True)

    def _refresh_responsive_layout(self, force_sidebar: bool = False) -> None:
        self._responsive_layout_job = None
        if self.root_split is None or self.sidebar_host is None or self.main_host is None:
            return
        try:
            total_width = max(self.root.winfo_width(), self.root.winfo_reqwidth())
            sidebar_target = self._preferred_sidebar_width(total_width)
            current = self.root_split.sashpos(0)
            max_sidebar = max(total_width - 720, self._sidebar_min_width)
            clamped_target = min(sidebar_target, max_sidebar)
            if force_sidebar or current < self._sidebar_min_width or current > max_sidebar:
                self.root_split.sashpos(0, clamped_target)
            elif current < (clamped_target - 90) or current > (clamped_target + 90):
                self.root_split.sashpos(0, clamped_target)
        except tk.TclError:
            return

    def _preferred_sidebar_width(self, total_width: int) -> int:
        available = max(total_width, 900)
        if available < 1180:
            target = int(available * 0.38)
        elif available < 1440:
            target = int(available * 0.33)
        else:
            target = int(available * 0.295)
        target = max(self._sidebar_min_width, min(self._sidebar_max_width, target))
        return min(target, max(total_width - 640, self._sidebar_min_width))
