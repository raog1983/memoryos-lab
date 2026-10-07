"""Run real database tests and preserve an honest machine-readable report."""
import json
import os
from pathlib import Path
import sys
import unittest
from datetime import datetime, timezone


def main():
    report={'started_at':datetime.now(timezone.utc).isoformat(),'status':'blocked',
            'database_tests_executed':False}
    destination=Path('integration_results.json')
    if not os.getenv('DATABASE_URL'):
        report['reason']='DATABASE_URL missing'
        destination.write_text(json.dumps(report,indent=2))
        return 2
    try:
        suite=unittest.defaultTestLoader.loadTestsFromName('test_postgres')
        result=unittest.TextTestRunner(verbosity=2).run(suite)
        report.update(status='passed' if result.wasSuccessful() else 'failed',
            database_tests_executed=result.testsRun>0,tests_run=result.testsRun,
            errors=[{'test':str(t),'traceback':trace} for t,trace in result.errors],
            failures=[{'test':str(t),'traceback':trace} for t,trace in result.failures],
            skipped=[{'test':str(t),'reason':reason} for t,reason in result.skipped])
        return 0 if result.wasSuccessful() else 1
    except Exception as exc:
        report.update(status='failed',reason=type(exc).__name__)
        return 1
    finally:
        report['finished_at']=datetime.now(timezone.utc).isoformat()
        destination.write_text(json.dumps(report,indent=2))

if __name__=='__main__':sys.exit(main())
