# coding=utf-8
# 参赛队伍的AI要求:
#
# 须写在Player类里
#
# 须实现两个方法:
#
# __init__(self, isFirst, array):
#   -> 初始化
#   -> 参数: isFirst是否先手, 为bool变量, isFirst = True 表示先手
#   -> 参数: array随机序列, 为一个长度等于总回合数的list
#
# output(self, currentRound, board, mode):
#   -> 给出己方的决策(下棋的位置或合并的方向)
#   -> 参数: currentRound当前轮数, 为从0开始的int
#   -> 参数: board棋盘对象
#   -> 参数: mode模式, mode = 'position' 对应位置模式, mode = 'direction' 对应方向模式
#   -> 返回: 位置模式返回tuple (row, column), row行, 从上到下为0到3的int; column列, 从左到右为0到7的int
#   -> 返回: 方向模式返回direction = 0, 1, 2, 3 对应 上, 下, 左, 右
#
# 其余的属性与方法请自行设计

import constants as c


class Player:
    class DecisionTreeNode:
        """

        :param board: 当前棋局
        :param depth: 决策树深度,depth % 4 == 0,1,2,3表示先手下棋，后手下棋，先手移动，后手移动
        :param prevoperation:
        """

        def __init__(self, board, depth, isFirst, parent=None):
            self.board = board
            self.depth = depth
            self.isFirst = isFirst
            self.currentRound = depth // 4
            self.currentPlayer = False if depth % 2 else True
            self.mode = (depth % 4) // 2
            self.parent = parent
            self.value = 0
            self.children = dict()
            self.bestOperation = None

        def search(self, maxDepth):
            if self.depth == maxDepth:
                self.value = self.evaluate()
                return

            if not self.children:
                if self.mode == 0:  # 下棋
                    # posList = list(self.board.getNone(not self.currentPlayer))
                    posList = [self.board.getNext(self.currentPlayer, self.currentRound)] if self.board.getNext(
                        self.currentPlayer, self.currentRound) != () else []
                    for pos in posList:  # 对方下棋位置
                        newBoard = self.board.copy()
                        newBoard.add(self.currentPlayer, pos)
                        newNode = Player.DecisionTreeNode(newBoard, self.depth + 1, self.isFirst, self)
                        newNode.search(maxDepth)
                        self.children[pos] = newNode
                else:
                    for direction in range(4):
                        newBoard = self.board.copy()
                        if newBoard.move(self.currentPlayer, direction):
                            newNode = Player.DecisionTreeNode(newBoard, self.depth + 1, self.isFirst, self)
                            newNode.search(maxDepth)
                            self.children[direction] = newNode
                if not self.children:
                    newBoard = self.board.copy()
                    newNode = Player.DecisionTreeNode(newBoard, self.depth + 1, self.isFirst, self)
                    self.children[None] = newNode
            else:
                for child in self.children.values():
                    child.search(maxDepth)

            self.value = list(self.children.values())[0].value
            for child in self.children.keys():
                if (self.children[child].value >= self.value and self.currentPlayer == self.isFirst) or \
                        (self.children[child].value <= self.value and self.currentPlayer != self.isFirst):
                    self.value = self.children[child].value
                    self.bestOperation = child

        def evaluate(self):
            value = sum(map(lambda x: 0X10 ** x, self.board.getScore(self.isFirst))) - \
                    sum(map(lambda x: 0X10 ** x, self.board.getScore(not self.isFirst)))
            return value

        def inorderTree(self):
            ret = [(self.bestOperation, self.value)]
            for child in self.children:
                ret.append(child)
                ret.append(self.children[child].inorderTree())
            return ret

        def __str__(self):
            return str(self.inorderTree())

        __repr__ = __str__

    class DecisionTree:
        def __init__(self, isFirst, array):
            nullBoard = c.Chessboard(array)
            self.root = Player.DecisionTreeNode(nullBoard, 0, isFirst)
            self.currentDepth = 0

        def search(self, depth):
            self.root.search(self.root.depth + depth)

        def applyOperation(self, operation, currentBoard):
            if operation in self.root.children:
                self.root = self.root.children[operation]
            else:  # "没听说过的"决策
                self.root = Player.DecisionTreeNode(currentBoard.copy(), self.root.depth + 1, self.root.isFirst)

        def getbestOperation(self):
            return self.root.bestOperation

    def __init__(self, isFirst, array):
        # 初始化
        self.isFirst = isFirst
        self.array = array
        self.decisionTree = self.DecisionTree(self.isFirst, array)
        self.maxDepth = 10
        self.decisionTree.search(self.maxDepth)

    def output(self, currentRound, board, mode):
        if currentRound == 0 and mode == 'position' and self.isFirst:
            pass
        elif currentRound != 0 and board.getDecision(self.isFirst) == ():
            # 己方被跳过，重建
            depth = 4 * currentRound
            depth += 0 if mode == 'position' else 2
            depth += 0 if self.isFirst else 1
            self.decisionTree.root = self.DecisionTreeNode(board.copy(), depth, self.isFirst)
        else:
            lastOperation = board.getDecision(not self.isFirst)
            lastOperation = None if lastOperation == () else (lastOperation[0] if len(lastOperation) == 1 else lastOperation)
            self.decisionTree.applyOperation(lastOperation, board)
        self.decisionTree.search(self.maxDepth)
        bestOperation = self.decisionTree.getbestOperation()
        self.decisionTree.applyOperation(bestOperation, None)
        return bestOperation


if __name__ == '__main__':
    player = Player(True, [i for i in range(1000)])
    board = c.Chessboard([i for i in range(1000)])
    board.add(True, (0, 0), 2)
    board.add(True, (1, 0), 2)
    board.add(True, (2, 0), 2)
    board.add(True, (3, 0), 2)
    print(board)
    node = Player.DecisionTreeNode(board, 2, isFirst=True)
    node.search(3)
    print(node.bestOperation)
    print(node)

