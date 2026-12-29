// Headless, synchronous BehaviorTree.CPP binding. No ROS transport or actuator.
// The owner supplies leaf decisions, never a fabricated trace of the tick.
#include <behaviortree_cpp_v3/bt_factory.h>
#include <memory>
#include <vector>

namespace {
using namespace BT;
using Execute = int (*)(const char*);
using Describe = void (*)(int, int, int, const char*, const char*);
using Changed = void (*)(int, int, int);

class Leaf : public ActionNodeBase {
 public:
  Leaf(const std::string& name, const NodeConfiguration& config, Execute fn)
      : ActionNodeBase(name, config), execute_(fn) {}
  NodeStatus tick() override {
    int status = execute_(registrationName().c_str());
    if (status < 1 || status > 3) throw RuntimeError("invalid leaf result");
    return static_cast<NodeStatus>(status);
  }
  void halt() override { resetStatus(); }
 private:
  Execute execute_;
};

struct Session {
  Tree tree;
  std::vector<TreeNode::StatusChangeSubscriber> subscriptions;

  void visit(TreeNode* node, int parent, int order, Describe describe, Changed changed) {
    describe(node->UID(), parent, order, node->registrationName().c_str(), node->name().c_str());
    subscriptions.push_back(node->subscribeToStatusChange(
        [changed](TimePoint, const TreeNode& n, NodeStatus from, NodeStatus to) {
          changed(n.UID(), static_cast<int>(from), static_cast<int>(to));
        }));
    if (auto control = dynamic_cast<ControlNode*>(node)) {
      int index = 0;
      for (auto child : control->children())
        visit(child, node->UID(), index++, describe, changed);
    }
  }
};
}  // namespace

extern "C" Session* patrol_open(const char* xml, Execute execute,
                                Describe describe, Changed changed) noexcept {
  try {
    BehaviorTreeFactory factory;
    for (const char* id : {"Cancelled", "Stop", "Localized", "Plan", "Follow", "Arrival", "Dwell"}) {
      factory.registerBuilder<Leaf>(id, [execute](const std::string& name, const NodeConfiguration& c) {
        return std::make_unique<Leaf>(name, c, execute);
      });
    }
    auto session = std::make_unique<Session>();
    session->tree = factory.createTreeFromText(xml);
    session->visit(session->tree.rootNode(), -1, 0, describe, changed);
    return session.release();
  } catch (...) { return nullptr; }
}

extern "C" int patrol_tick(Session* s, int reset) noexcept {
  try {
    if (reset) s->tree.haltTree();
    return static_cast<int>(s->tree.tickRoot());
  } catch (...) { return -1; }
}

extern "C" void patrol_close(Session* s) noexcept { delete s; }
