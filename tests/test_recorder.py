from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock,patch
from PIL import Image
from tools.record_window import WindowRecorder

class RecorderTests(unittest.TestCase):
    def test_no_recording_before_f8(self):
        root=MagicMock();app=MagicMock()
        with patch('tools.record_window.ImageGrab.grab') as capture:
            rec=WindowRecorder(root,app)
            self.assertIsNone(rec.writer);capture.assert_not_called()
    def test_f8_starts_then_stops_and_releases(self):
        root=MagicMock();app=MagicMock();root.winfo_id.return_value=123
        with tempfile.TemporaryDirectory() as folder,patch('tools.record_window.ROOT',Path(folder)),patch('tools.record_window.ImageGrab.grab',return_value=Image.new('RGB',(64,48))) as capture,patch('tools.record_window.cv2.VideoWriter') as make:
            writer=make.return_value;writer.isOpened.return_value=True
            rec=WindowRecorder(root,app);rec.toggle()
            capture.assert_called_with(window=123)
            self.assertIs(rec.writer,writer);writer.write.assert_called_once()
            rec.toggle();writer.release.assert_called_once();self.assertIsNone(rec.writer)
            root.after_cancel.assert_called_once()
    def test_close_finalizes_before_app_exit(self):
        root=MagicMock();app=MagicMock();rec=WindowRecorder(root,app)
        writer=MagicMock();rec.writer=writer
        rec.close();writer.release.assert_called_once();app.close.assert_called_once()

if __name__=='__main__':unittest.main()
