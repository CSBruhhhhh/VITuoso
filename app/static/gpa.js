// The GPA tab has one row for each pinned course. This file adds and removes the rows, and
// HTMX asks the server to fill each one in (partials/gpa_row.html).

const gpaRows = document.getElementById("gpa-rows");

// Make the rows match the pins. Rows that are already there stay, so nothing typed is lost.
// pins.js calls this whenever the pins change.
function syncGpaRows() {
  for (const row of [...gpaRows.children]) {
    if (!pins.includes(row.dataset.course)) row.remove();
  }
  for (const code of pins) {
    if (document.getElementById("gpa-" + code)) continue;
    const row = document.createElement("section");
    row.id = "gpa-" + code;
    row.className = "gpa-row";
    row.dataset.course = code;
    row.innerHTML = '<p class="muted">Loading...</p>';
    row.setAttribute("hx-get", "/ui/gpa/row?course=" + code);
    row.setAttribute("hx-trigger", "load");
    gpaRows.append(row);
    htmx.process(row); // tells HTMX to look at an element that was not there before
  }
  document.getElementById("gpa-empty").hidden = pins.length > 0;
}

syncGpaRows();
