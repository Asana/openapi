setup:
ifndef OPENAPI_DIR
	$(error OPENAPI_DIR is not set. Please see https://app.asana.com/0/0/1200652548580470/f before running)
endif
	cd $$OPENAPI_DIR && pip install -r requirements.txt

build_spec:
ifndef OPENAPI_DIR
	$(error OPENAPI_DIR is not set. Please see https://app.asana.com/0/0/1200652548580470/f before running)
endif
	python "$$OPENAPI_DIR/build.py"
	python "$$OPENAPI_DIR/github_actions_scripts/export_public_artifacts.py" --destination "$(CURDIR)"
