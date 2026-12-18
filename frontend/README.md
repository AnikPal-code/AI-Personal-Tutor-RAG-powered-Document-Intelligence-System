# AI Tutor frontend

Open `demo.html` in a browser to try the workspace with sample notes. The preview works from disk.

For your own documents, follow the [project setup](../README.md) and open [the local tutor](http://127.0.0.1:3000/). The workspace shows the server's indexed files, which document is active for the next question, and a preview of its text.

Click one of the suggested questions under the latest reply to continue studying the current document. When configured, the optional **Use OpenAI replies** control turns on generative responses from OpenAI for the current session.

The frontend connects to the tutor API at http://127.0.0.1:8000. Change `API_BASE_URL` in `config.js` if you run the API at a different local address.
