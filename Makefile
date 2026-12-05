# Every target is a thin wrapper. Without make (Windows), run the command on the right
# of each target directly, for example:  uv run python -m workshop lab1
#
#   make lab1                your TODO
#   make lab1 SOLUTION=1     reference answer (catch up, nobody waits)
#   make lab1 MOCK=1         scripted model, no network

FLAGS := $(if $(SOLUTION),--solution,) $(if $(MOCK),--mock,)
RUN := uv run python -m workshop

.PHONY: check doctor live status hook lab1 lab2 lab3 lab4 lab5 labs deploy deploy-source deploy-own \
        cloud-call cloud-private cloud-shortcut cloud-logs test clean-runs

check doctor:
	$(RUN) doctor

live:
	$(RUN) live

status:
	$(RUN) status

hook:
	$(RUN) hook

lab1 lab2 lab3 lab4:
	$(RUN) $@ $(FLAGS)

lab5:
	$(RUN) lab5 $(FLAGS) $(if $(RUNS),--runs $(RUNS),) $(if $(MODELS),--models $(MODELS),)

# CI and rehearsal: every lab with the reference answers and the scripted model.
labs:
	$(RUN) lab1 --solution --mock
	$(RUN) lab2 --solution --mock
	$(RUN) lab3 --solution --mock
	$(RUN) lab4 --solution --mock
	$(RUN) lab5 --solution --mock --runs 2

# Lab 6 runs in Cloud Shell, where gcloud is already logged in.
deploy:
	bash cloud/deploy.sh image

deploy-source:
	bash cloud/deploy.sh source

deploy-own:
	bash cloud/deploy_own.sh


cloud-call:
	bash cloud/call.sh

cloud-private:
	bash cloud/call.sh anonymous

cloud-shortcut:
	bash cloud/call.sh shortcut

cloud-logs:
	bash cloud/logs.sh

test:
	uv run pytest -q

clean-runs:
	rm -rf runs
