import sys


def self_test(gui: bool = False):
    # Exercise bundled imports without downloading a model or using a real movie.
    import tkinterdnd2
    import faster_whisper
    import av
    import ctranslate2
    import onnxruntime
    import tokenizers
    from subtitle_sync.app_settings import asset_path
    assert asset_path('subtitlesync.ico').is_file()
    assert asset_path('subtitlesync-header.png').is_file()
    from subtitle_sync.gui import SubtitleSyncApp, HAS_DND
    from subtitle_sync.srt import Cue
    from subtitle_sync.ass import loads as load_ass
    from subtitle_sync.alignment import align, align_speech_spans, Word
    assert HAS_DND
    assert align([Cue('1',1,3,'test')],[Word(1.5,2,.99,True)])[0].changed
    assert align_speech_spans([Cue('1',1,3,'test')],[Word(1.5,2,.99,True)])[0].changed
    doc=load_ass('[Events]\nFormat: Start, End, Text\nDialogue: 0:00:01.00,0:00:03.00,test\n')
    assert '0:00:01.50' in doc.render([doc.cues[0].retimed(1.5,3)])
    if gui:
        from subtitle_sync.subtitles import SubtitleDocument
        app=SubtitleSyncApp();app.update()
        # Keep the smoke test independent of the user's saved settings.
        app.settings['offset']='0';app.max_advance.set(1.25);app.max_delay.set(3.0)
        app._set_preference(.25,commit=False);assert app.preference_canvas.find_all()
        assert app._logo_header is not None
        app.document=SubtitleDocument('.srt',[Cue('1',1,3,'Preview test')])
        app._loaded=([Word(1.5,2.5,.99,True)],4.0,'Fast test',True)
        app._recalculate(initial=True);app.update_idletasks()
        assert app._preview[0].start==1.75
        assert app.canvas.find_all()
        # Verify controls fit the window before and after repeated cached timing adjustments.
        def footer_visible():
            app.update_idletasks()
            for widget in (app.export_button,app.review_toggle,app.folder_button):
                assert widget.winfo_ismapped()
                assert widget.winfo_rooty()+widget.winfo_height()<=app.winfo_rooty()+app.winfo_height()+1
                assert widget.winfo_rootx()+widget.winfo_width()<=app.winfo_rootx()+app.winfo_width()+1
        footer_visible()
        for value in (-.45,.5,0,.25):
            app._set_preference(value,commit=False);app._recalculate()
            assert app._preview_error is None
            assert app._preview
            assert str(app.export_button.cget('state'))=='normal'
            footer_visible()
        app._toggle_editor();app.update();footer_visible()
        app._toggle_editor();app.update();footer_visible()
        assert app.resizable()==(0,0)
        from subtitle_sync.dialogs import centered_position,monitor_work_area,window_rectangle,move_window
        from subtitle_sync.app_settings import MODES
        left,top,work_w,work_h=monitor_work_area(app)
        move_window(app,left+45,top+35);app.update()
        original=dict(app.settings)
        def check_popup(dialog):
            app.update_idletasks()
            app.update()
            parent=window_rectangle(app);x,y,w,h=window_rectangle(dialog)
            expected=centered_position(parent,(w,h),monitor_work_area(app))
            assert abs(x-expected[0])<=12 and abs(y-expected[1])<=12,(parent,(x,y,w,h),expected)
            assert dialog.grab_current()==dialog
            assert dialog.resizable()==(0,0)
            assert dialog.footer.winfo_ismapped()
            for btn in dialog.footer.winfo_children():
                if btn.winfo_manager():
                    assert btn.winfo_rooty()+btn.winfo_height()<=dialog.winfo_rooty()+dialog.winfo_height()+1
        settings=app._settings();check_popup(settings)
        settings._values['mode'].set(MODES[0]);app.update_idletasks()
        assert str(settings._model_widget.cget('state'))=='disabled'
        settings._values['mode'].set(MODES[1]);app.update_idletasks()
        assert str(settings._language_widget.cget('state'))=='readonly'
        settings.close();assert app.settings==original
        # Reopen after moving the main window; center uses the new location.
        move_window(app,left+100,top+80);app.update()
        about=app._about();check_popup(about);about.close()
        help_dialog=app._help();check_popup(help_dialog)
        for button in help_dialog._topic_buttons:button.invoke();app.update_idletasks()
        check_popup(help_dialog);help_dialog.close()
        app._toggle_editor();app.update()
        review=app._review();check_popup(review);review.close()
        assert app.grab_current() is None
        app.destroy()

if __name__=='__main__':
    if '--self-test' in sys.argv:
        self_test()
    elif '--ui-smoke-test' in sys.argv:
        self_test(gui=True)
    else:
        try:
            from subtitle_sync.gui import main
            main()
        except Exception as exc:
            from subtitle_sync.diagnostics import record_error
            path=record_error(type(exc),exc,exc.__traceback__)
            try:
                import tkinter as tk
                from tkinter import messagebox
                root=tk.Tk();root.withdraw()
                messagebox.showerror('SubtitleSync could not start',f'{exc}\n\nDetails: {path}')
                root.destroy()
            except Exception:
                if sys.stderr:print(f'SubtitleSync could not start: {exc} (details: {path})',file=sys.stderr)
            sys.exit(1)
