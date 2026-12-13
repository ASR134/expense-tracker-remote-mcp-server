This is the remote version on expense-tracker-local-mcp-server.

Its url - https://expense-tracker-remote-mcp-server-aubo.onrender.com/mcp

But there are some issues -
1. If using this remote server for multiple users there is no concurrency as it uses synchronous SQLite db. Although SQLite has asynchronous version but its concurrency writes
   are not that good as of postgreql.
2.  No authentication
3.  No authorization - any user could see expenses of other users.

So we must resolve these 3 issues if building it further - use postgresql
