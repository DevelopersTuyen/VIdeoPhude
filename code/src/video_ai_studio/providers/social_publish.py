"""Official YouTube resumable uploads and Meta file-handle publishing."""

import re
from urllib.parse import quote, urlsplit

from video_ai_studio.domain.workflow import Progress, WorkflowError, check_cancel


class OfficialPublisher:
    def __init__(self, auth):
        self.auth = auth
        self.http = auth.http

    def headers(self, post, cancel, *, user=False):
        return {"Authorization": "Bearer " + self.auth.token(post.account, cancel, user=user)}

    def publish(self, post, media, session, save, committing, report, cancel):
        if post.platform == "youtube":
            return self._youtube(post, media, session, save, committing, report, cancel)
        return self._facebook(post, media, session, save, committing, report, cancel)

    @staticmethod
    def youtube_session(url):
        parsed = urlsplit(url)
        if (
            parsed.scheme != "https"
            or parsed.hostname not in {"www.googleapis.com", "youtube.googleapis.com"}
            or parsed.port not in {None, 443}
            or parsed.username
            or parsed.password
            or not parsed.path.startswith("/upload/youtube/")
        ):
            raise WorkflowError("social.endpoint_error")
        return url

    @staticmethod
    def _remote_id(data):
        value = data.get("id", "")
        if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value):
            raise WorkflowError("social.service_error")
        return value

    def youtube_probe(self, post, session, cancel):
        url = self.youtube_session(session["url"])
        return self.http.request(
            "PUT",
            url,
            cancel,
            headers=self.headers(post, cancel)
            | {"Content-Length": "0", "Content-Range": f"bytes */{post.size}"},
            content=b"",
        )

    @staticmethod
    def _offset(response, size):
        value = response.headers.get("Range", "")
        if not value:
            return 0
        match = re.fullmatch(r"bytes=0-([0-9]+)", value)
        if not match or not 0 < int(match[1]) + 1 <= size:
            raise WorkflowError("social.service_error")
        return int(match[1]) + 1

    def _youtube(self, post, media, session, save, committing, report, cancel):
        if not session.get("url"):
            response = self.http.request(
                "POST",
                "https://www.googleapis.com/upload/youtube/v3/videos",
                cancel,
                params={"uploadType": "resumable", "part": "snippet,status"},
                headers=self.headers(post, cancel)
                | {"X-Upload-Content-Length": str(post.size), "X-Upload-Content-Type": "video/mp4"},
                json={
                    "snippet": {
                        "title": post.title,
                        "description": post.description,
                        "categoryId": "22",
                    },
                    "status": {
                        "privacyStatus": post.privacy,
                        "selfDeclaredMadeForKids": post.made_for_kids,
                        "containsSyntheticMedia": post.synthetic,
                    },
                },
            )
            if response.status_code not in {200, 201}:
                raise WorkflowError("social.service_error")
            session = {"url": self.youtube_session(response.headers.get("Location", ""))}
            save(session)
            offset = 0
        else:
            response = self.youtube_probe(post, session, cancel)
            if response.status_code in {200, 201}:
                return self._remote_id(response.json())
            if response.status_code != 308:
                raise WorkflowError("social.session_expired")
            offset = self._offset(response, post.size)
        with media.open("rb") as stream:
            stream.seek(offset)
            while offset < post.size:
                check_cancel(cancel)
                chunk = stream.read(min(4 * 1024 * 1024, post.size - offset))
                if not chunk:
                    raise WorkflowError("social.media_changed")
                end = offset + len(chunk)
                if end == post.size:
                    committing()
                response = self.http.request(
                    "PUT",
                    session["url"],
                    cancel,
                    headers=self.headers(post, cancel)
                    | {
                        "Content-Type": "video/mp4",
                        "Content-Length": str(len(chunk)),
                        "Content-Range": f"bytes {offset}-{end - 1}/{post.size}",
                    },
                    content=chunk,
                )
                if response.status_code in {200, 201}:
                    return self._remote_id(response.json())
                if response.status_code != 308:
                    raise WorkflowError("social.service_error")
                confirmed = self._offset(response, post.size)
                if not offset < confirmed <= end:
                    raise WorkflowError("social.service_error")
                offset = confirmed
                stream.seek(offset)
                report(
                    Progress(
                        "social",
                        percent=min(94, offset * 94 // post.size),
                        message="social.uploading",
                    )
                )
        raise WorkflowError("social.uncertain_hint")

    def _graph(self, post):
        _, creds = self.auth.store.account(post.account)
        version = creds.get("graph_version", "")
        app = str(creds.get("app_id", ""))
        if not re.fullmatch(r"v[0-9]+\.0", version) or not re.fullmatch(r"[0-9]+", app):
            raise WorkflowError("social.reconnect")
        return f"https://graph.facebook.com/{version}", version, app

    def _facebook(self, post, media, session, save, committing, report, cancel):
        graph, version, app = self._graph(post)
        if not session.get("handle"):
            if not session.get("upload"):
                data = self.http.data(
                    "POST",
                    graph + f"/{app}/uploads",
                    cancel,
                    headers=self.headers(post, cancel, user=True),
                    params={
                        "file_name": "video.mp4",
                        "file_length": post.size,
                        "file_type": "video/mp4",
                    },
                )
                upload = data.get("id", "")
                if not isinstance(upload, str) or not re.fullmatch(
                    r"upload:[A-Za-z0-9_:=.?&-]{1,2048}", upload
                ):
                    raise WorkflowError("social.service_error")
                session = {"upload": upload}
                save(session)
                offset = 0
            else:
                data = self.http.data(
                    "GET",
                    graph + "/" + quote(session["upload"], safe=":"),
                    cancel,
                    headers=self.headers(post, cancel, user=True),
                )
                offset = int(data.get("file_offset", -1))
                if not 0 <= offset < post.size:
                    raise WorkflowError("social.session_expired")

            def chunks():
                with media.open("rb") as stream:
                    stream.seek(offset)
                    sent = offset
                    while chunk := stream.read(1024 * 1024):
                        check_cancel(cancel)
                        yield chunk
                        sent += len(chunk)
                        report(
                            Progress(
                                "social",
                                percent=min(94, sent * 94 // post.size),
                                message="social.uploading",
                            )
                        )

            data = self.http.data(
                "POST",
                graph + "/" + quote(session["upload"], safe=":"),
                cancel,
                headers=self.headers(post, cancel, user=True)
                | {
                    "file_offset": str(offset),
                    "Content-Length": str(post.size - offset),
                    "Content-Type": "application/octet-stream",
                },
                content=chunks(),
            )
            if not isinstance(data.get("h"), str) or not data["h"] or len(data["h"]) > 16000:
                raise WorkflowError("social.service_error")
            session["handle"] = data["h"]
            save(session)
        committing()
        data = self.http.data(
            "POST",
            f"https://graph-video.facebook.com/{version}/{post.target}/videos",
            cancel,
            headers=self.headers(post, cancel),
            data={
                "title": post.title,
                "description": post.description,
                "fbuploader_video_file_chunk": session["handle"],
            },
        )
        return self._remote_id(data)

    def reconcile(self, post, session, cancel):
        if post.remote_id:
            return post.remote_id
        if post.platform == "youtube" and session.get("url"):
            response = self.youtube_probe(post, session, cancel)
            if response.status_code in {200, 201}:
                return self._remote_id(response.json())
            if response.status_code == 308:
                raise WorkflowError("social.incomplete_upload")
        # Meta publish can have succeeded without returning its ID. Never repeat that POST.
        raise WorkflowError("social.uncertain_hint")

    def status(self, post, cancel):
        if post.platform == "youtube":
            data = self.http.data(
                "GET",
                "https://www.googleapis.com/youtube/v3/videos",
                cancel,
                params={"part": "status,processingDetails", "id": post.remote_id},
                headers=self.headers(post, cancel),
            )
            items = data.get("items", [])
            if not items:
                raise WorkflowError("social.remote_missing")
            item = items[0]
            upload = item.get("status", {}).get("uploadStatus")
            processing = item.get("processingDetails", {}).get("processingStatus")
            if upload in {"rejected", "failed", "deleted"} or processing in {
                "failed",
                "terminated",
            }:
                raise WorkflowError("social.remote_rejected")
            return (
                upload == "processed" or processing == "succeeded",
                f"https://www.youtube.com/watch?v={post.remote_id}",
            )
        graph, _, _ = self._graph(post)
        data = self.http.data(
            "GET",
            graph + "/" + post.remote_id,
            cancel,
            params={"fields": "status,permalink_url"},
            headers=self.headers(post, cancel),
        )
        status = data.get("status", {}).get("video_status")
        if status in {"error", "expired"}:
            raise WorkflowError("social.remote_rejected")
        return status == "ready", f"https://www.facebook.com/watch/?v={post.remote_id}"
