from types import SimpleNamespace

from app.web.routers.pages import templates


def test_model_controls_stay_in_grid_after_live_filtering():
    for page, title, action in (
        ("settings", "Benutzer", "Benutzer hinzufügen"),
        ("models", "Modellprofile", "+ Modell erstellen"),
    ):
        result = templates.env.get_template("partials/table_fragment.html").render(
            page=page,
            a={"id": "sample"},
            ctl={"generation": 1},
            u={"role": "owner", "name": "test"},
            rows=[],
            request=SimpleNamespace(query_params={}),
            listing=dict(options={}, page=1, pages=1),
        )
        assert result.count(action) == 1
        assert result.index('data-grid="remote"') < result.index("<h2>" + title) < result.index(action)
        assert result.index(action) < result.index("list-toolbar")
        assert 'class="user-table"' in result
