for f in view/pyqt_views/*.ui;
  do [ -f "$f" ] &&
  poetry run pyuic6 "$f" -o "view/pyqt_generated/$(basename "${f%.ui}")_ui.py";
done
