"""Offline tests of the exact proposed command with real temporary Git repos."""
import os
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
CONFIG = json.loads((ROOT/'vercel.json').read_text())
COMMAND = CONFIG['ignoreCommand']
FILTER = (ROOT/'scripts/vercel-ignore-build.sh').read_text()
BRANCH = 'claude/agent-ground-truth'
PATHS = ['scripts/HOLON_CONTRACT.md','scripts/agent_context.py','scripts/holon_contract.py',
         'scripts/test_agent_context_holon.py','scripts/test_holon_contract.py',
         'scripts/test_source_reuse_context_holon.py','scripts/test_source_reuse_multitask_holon.py']

class FilterTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.repo=Path(self.temp.name)
        self.git('init','-q'); self.git('config','user.email','fixture@example.invalid'); self.git('config','user.name','Fixture')
        for path in PATHS+['hub/src/app.tsx','packages/shared/x.ts','package-lock.json','package.json','vercel.json','scripts/another.py']:
            self.write(path,'original')
        self.write('scripts/vercel-ignore-build.sh', FILTER)
        self.write('vercel.json',json.dumps(CONFIG))
        self.base=self.commit('base')

    def git(self,*args):
        return subprocess.run(['git',*args],cwd=self.repo,check=True,capture_output=True,text=True).stdout.strip()
    def write(self,path,body):
        p=self.repo/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(body)
    def commit(self,msg):
        self.git('add','-A');self.git('commit','-qm',msg);return self.git('rev-parse','HEAD')
    def change(self,path='scripts/agent_context.py'):
        self.write(path,'changed'); return self.commit(path)
    def check(self,expected,**overrides):
        env={**os.environ,'VERCEL_ENV':'preview','VERCEL_GIT_COMMIT_REF':BRANCH,'VERCEL_GIT_PREVIOUS_SHA':self.base,**overrides}
        p=subprocess.run(['sh','-c',COMMAND],cwd=self.repo,env=env,capture_output=True,text=True,timeout=5)
        self.assertEqual(p.returncode,expected,p.stderr)
    def test_all_seven_patch_paths_skip(self):
        for path in PATHS:self.write(path,'changed')
        self.commit('TAR-12 patch');self.check(0)
    def test_no_tree_change_skip(self):self.check(0)
    def test_production_never_skips(self):self.change();self.check(1,VERCEL_ENV='production')
    def test_unknown_environment_builds(self):self.change();self.check(1,VERCEL_ENV='')
    def test_other_branch_builds(self):self.change();self.check(1,VERCEL_GIT_COMMIT_REF='main')
    def test_first_deployment_builds(self):self.change();self.check(1,VERCEL_GIT_PREVIOUS_SHA='')
    def test_invalid_sha_builds(self):self.change();self.check(1,VERCEL_GIT_PREVIOUS_SHA='HEAD^')
    def test_nonexistent_sha_builds(self):self.change();self.check(1,VERCEL_GIT_PREVIOUS_SHA='f'*40)
    def test_hub_change_builds(self):self.change('hub/src/app.tsx');self.check(1)
    def test_shared_change_builds(self):self.change('packages/shared/x.ts');self.check(1)
    def test_lockfile_change_builds(self):self.change('package-lock.json');self.check(1)
    def test_root_package_change_builds(self):self.change('package.json');self.check(1)
    def test_configuration_change_builds(self):self.change('vercel.json');self.check(1)
    def test_other_script_builds(self):self.change('scripts/another.py');self.check(1)
    def test_previous_success_not_parent_commit(self):
        self.change('hub/src/app.tsx');self.change();self.check(1)
        self.assertEqual(self.git('diff','--name-only','HEAD^','HEAD'),'scripts/agent_context.py')
    def test_many_agent_commits_skip(self):self.change();self.change('scripts/holon_contract.py');self.check(0)
    def test_rename_from_hub_into_excluded_path_builds(self):
        (self.repo/'scripts/agent_context.py').unlink(); self.git('mv','hub/src/app.tsx','scripts/agent_context.py'); self.commit('rename');self.check(1)
    def test_divergent_previous_deployment_builds(self):
        self.git('checkout','-qb','other');other=self.change();self.git('checkout','--detach',self.base);self.change('scripts/holon_contract.py');self.check(1,VERCEL_GIT_PREVIOUS_SHA=other)
    def test_shallow_missing_previous_commit_builds(self):
        self.change();target=self.repo.parent/(self.repo.name+'-shallow');self.addCleanup(lambda:__import__('shutil').rmtree(target,ignore_errors=True))
        subprocess.run(['git','clone','-q','--depth=1',self.repo.as_uri(),str(target)],check=True);self.repo=target;self.check(1)
    def test_wrong_root_directory_never_skips(self):
        # The root project command must not skip when executed in the wrong directory.
        self.change();root=self.repo;self.repo=root/'hub';self.check(2)

    def test_bootstrap_filter_change_builds(self):
        self.write('scripts/vercel-ignore-build.sh', FILTER+'\n# reviewed change\n'); self.commit('filter update'); self.check(1)
    def test_bootstrap_config_change_builds(self):
        self.change('vercel.json'); self.check(1)
    def test_missing_script_never_skips(self):
        (self.repo/'scripts/vercel-ignore-build.sh').unlink(); self.commit('missing filter'); self.check(2)
    def test_other_changed_path_with_newline_builds(self):
        self.change('hub/odd\nfile.ts'); self.check(1)
    def test_all_original_build_settings_preserved(self):
        self.assertEqual(COMMAND,'sh scripts/vercel-ignore-build.sh')
        self.assertLessEqual(len(COMMAND),256)
        self.assertEqual({k:v for k,v in CONFIG.items() if k!='ignoreCommand'}, {
            'framework':'vite', 'buildCommand':'cd hub && npm install && npm run build',
            'outputDirectory':'hub/dist','installCommand':"echo 'install handled per-product'",
            'rewrites':[{'source':'/(.*)','destination':'/index.html'}]})

if __name__=='__main__':unittest.main()
