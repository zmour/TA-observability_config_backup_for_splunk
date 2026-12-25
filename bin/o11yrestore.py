"""| o11yrestore account=<name> mode=dry|apply: restores the copies found in _raw."""
import sys

import import_declare_test  # noqa: F401  adds the lib folder of the add-on to the path
import o11y_restore as core
import ta_core
import ta_glue
from solnlib import conf_manager
from splunklib.searchcommands import Configuration, EventingCommand, Option, dispatch, validators


@Configuration()
class O11yRestore(EventingCommand):
    """
    ##Syntax
    o11yrestore account=<name> mode=dry|apply
    ##Description
    Restores detectors, dashboards, dashboard groups and charts from the copies in _raw. At most 20 objects in one search.
    """

    account = Option(require=True)
    mode = Option(require=False, default="dry", validate=validators.Set("dry", "apply"))

    def _open(self):
        key = self.metadata.searchinfo.session_key
        settings = conf_manager.ConfManager(key, ta_glue.ADDON, realm="__REST_CREDENTIAL__#%s#configs/conf-%s" % (ta_glue.ADDON, ta_glue.SETTINGS_CONF)).get_conf(ta_glue.SETTINGS_CONF, refresh=True)
        account = ta_glue._conf(key, ta_glue.ACCOUNT_CONF).get(self.account)
        return account, ta_core.Http(proxies=ta_glue.build_proxies(ta_glue._stanza(settings, "proxy")))

    def transform(self, records):
        opened, n = None, 0
        for rec in records:
            copy = core.read(rec.get("_raw"))
            if not copy:
                continue
            n += 1
            row = {"kind": copy.get("kind", ""), "id": copy.get("id", ""), "name": copy.get("name", ""), "copy": copy.get("time", "")}
            if n > 20:
                yield dict(row, result="Not restored", detail="At most 20 objects in one search", new_id="")
                continue
            try:
                opened = opened or self._open()
                result, detail, oid = core.restore(copy, opened[0], opened[1], self.mode == "apply")
            except ta_core.ApiError as exc:
                result, detail, oid = "Not restored", str(exc)[:300], ""
            except Exception as exc:
                result, detail, oid = "Not restored", "%s: check the account name and your rights" % type(exc).__name__, ""
            yield dict(row, result=result, detail=detail, new_id=oid)


if __name__ == "__main__":
    dispatch(O11yRestore, sys.argv, sys.stdin, sys.stdout, __name__)
